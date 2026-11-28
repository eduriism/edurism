"""Structured output from Amazon Bedrock via the Converse API with a forced tool.

    data, usage = converse_structured(prompt, json_schema, tool_name="submit_questions")

The model is given exactly one tool whose `inputSchema` is `json_schema`, and `toolChoice` forces
it, so the reply is the tool's input (a dict). The schema is NOT guaranteed by Bedrock: callers
must validate `data` in code (CLAUDE.md). Forced tool choice needs a model that supports it
(Anthropic Claude 3+ on Bedrock does).

Config (env, with explicit overrides as keyword arguments):
  BEDROCK_MODEL_ID  required, e.g. the EU inference profile id from the console (starts with "eu.")
  AWS_REGION        default eu-west-1
  AWS_PROFILE       optional named profile; otherwise the default boto3 credential chain

boto3/botocore only, so the /translate Lambda (A6) can import it.
"""

from __future__ import annotations

import functools
import logging
import os
import random
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from botocore.exceptions import (
    ClientError,
    ConnectionClosedError,
    EndpointConnectionError,
    ReadTimeoutError,
)

log = logging.getLogger("pipeline.bedrock")

DEFAULT_REGION = "eu-west-1"
RETRYABLE_CODES = frozenset(
    {
        "ThrottlingException",
        "ServiceUnavailableException",
        "ModelNotReadyException",
        "InternalServerException",
        "ModelTimeoutException",
        "TooManyRequestsException",
    }
)
# Anthropic Claude models from generation 5 on reject `temperature` (ValidationException:
# "`temperature` is deprecated for this model"), e.g. eu.anthropic.claude-haiku-5-5.
_NO_TEMPERATURE_MODEL = re.compile(r"anthropic\.claude-(?:opus|sonnet|haiku)-(\d+)")


def supports_temperature(model_id: str) -> bool:
    """False for models that reject `inferenceConfig.temperature`."""
    m = _NO_TEMPERATURE_MODEL.search(model_id)
    return not (m and int(m.group(1)) >= 5)


_TRANSPORT_ERRORS = (EndpointConnectionError, ConnectionClosedError, ReadTimeoutError)


class BedrockError(RuntimeError):
    """A Bedrock call failed (after retries, or with a non-retryable error)."""

    def __init__(self, message: str, *, code: str | None = None, attempts: int = 1) -> None:
        super().__init__(message)
        self.code = code
        self.attempts = attempts
        self.usage: Usage | None = None  # set when tokens were spent (e.g. StructuredOutputError)


class BedrockConfigError(BedrockError):
    """Missing configuration, e.g. BEDROCK_MODEL_ID is not set."""


class StructuredOutputError(BedrockError):
    """The model answered, but not with a usable call of the forced tool.

    `stop_reason` is the reply's stopReason ("max_tokens": the reply was cut off)."""

    stop_reason: str | None = None


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int
    latency_ms: int
    model_id: str
    attempts: int = 1

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass
class UsageTotals:
    """Accumulates Usage over a run, for the run logs."""

    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    retries: int = 0
    failed_calls: int = 0
    per_call: list[dict] = field(default_factory=list)

    def add(self, usage: Usage, label: str = "") -> None:
        self.calls += 1
        self.input_tokens += usage.input_tokens
        self.output_tokens += usage.output_tokens
        self.latency_ms += usage.latency_ms
        self.retries += usage.attempts - 1
        self.per_call.append(
            {
                "label": label,
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "latency_ms": usage.latency_ms,
                "attempts": usage.attempts,
            }
        )

    def as_dict(self) -> dict:
        return {
            "calls": self.calls,
            "failed_calls": self.failed_calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.input_tokens + self.output_tokens,
            "latency_ms": self.latency_ms,
            "retries": self.retries,
            "per_call": self.per_call,
        }


# ----------------------------------------------------------------------------- config + client


def resolve_model_id(model_id: str | None = None) -> str:
    value = model_id or os.environ.get("BEDROCK_MODEL_ID", "").strip()
    if not value:
        raise BedrockConfigError(
            "BEDROCK_MODEL_ID is not set. Copy the EU inference profile id of an enabled Claude "
            "model from the Bedrock console (eu-west-1) and set BEDROCK_MODEL_ID, or pass "
            "--model-id."
        )
    return value


def resolve_region(region: str | None = None) -> str:
    return region or os.environ.get("AWS_REGION", "").strip() or DEFAULT_REGION


@functools.lru_cache(maxsize=8)
def _cached_client(region: str, profile: str | None) -> Any:
    import boto3  # lazy: importing this module must not need credentials or a network
    from botocore.config import Config

    session = boto3.Session(profile_name=profile) if profile else boto3.Session()
    # Retries are ours (below), so botocore's own retry layer is switched off.
    config = Config(
        retries={"total_max_attempts": 1, "mode": "standard"},
        connect_timeout=10,
        read_timeout=120,
    )
    return session.client("bedrock-runtime", region_name=region, config=config)


def get_client(region: str | None = None, profile: str | None = None) -> Any:
    """Lazily created, cached bedrock-runtime client."""
    profile = profile or os.environ.get("AWS_PROFILE", "").strip() or None
    return _cached_client(resolve_region(region), profile)


# ----------------------------------------------------------------------------- the call


def build_request(
    prompt: str,
    json_schema: dict,
    *,
    tool_name: str,
    model_id: str,
    system: str | None = None,
    tool_description: str | None = None,
    max_tokens: int = 2000,
    temperature: float = 0.0,
) -> dict:
    """The Converse request: one user message, one tool, toolChoice forcing that tool."""
    request: dict[str, Any] = {
        "modelId": model_id,
        "messages": [{"role": "user", "content": [{"text": prompt}]}],
        "toolConfig": {
            "tools": [
                {
                    "toolSpec": {
                        "name": tool_name,
                        "description": tool_description or f"Return the result as {tool_name}.",
                        "inputSchema": {"json": json_schema},
                    }
                }
            ],
            "toolChoice": {"tool": {"name": tool_name}},
        },
        "inferenceConfig": {"maxTokens": max_tokens},
    }
    if supports_temperature(model_id):
        request["inferenceConfig"]["temperature"] = temperature
    if system:
        request["system"] = [{"text": system}]
    return request


def extract_tool_input(response: dict, tool_name: str) -> dict:
    content = response.get("output", {}).get("message", {}).get("content", [])
    for block in content:
        tool_use = block.get("toolUse") if isinstance(block, dict) else None
        if tool_use and tool_use.get("name") == tool_name:
            data = tool_use.get("input")
            if not isinstance(data, dict):
                raise StructuredOutputError(f"tool {tool_name!r} input is not a JSON object")
            return data
    reason = response.get("stopReason")
    if reason == "max_tokens":
        err = StructuredOutputError("the reply hit maxTokens before the tool call was complete")
    else:
        err = StructuredOutputError(
            f"no {tool_name!r} tool call in the reply (stopReason={reason})"
        )
    err.stop_reason = reason
    raise err


def _error_code(exc: ClientError) -> str:
    return str(exc.response.get("Error", {}).get("Code", ""))


def _is_retryable(exc: Exception) -> bool:
    if isinstance(exc, _TRANSPORT_ERRORS):
        return True
    if isinstance(exc, ClientError):
        if _error_code(exc) in RETRYABLE_CODES:
            return True
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0)
        return isinstance(status, int) and status >= 500
    return False


def backoff_delay(attempt: int, *, base: float, cap: float, rng: random.Random) -> float:
    """Exponential backoff with full jitter: uniform(0, min(cap, base * 2**attempt))."""
    return rng.uniform(0.0, min(cap, base * (2**attempt)))


def converse_structured(
    prompt: str,
    json_schema: dict,
    *,
    tool_name: str,
    system: str | None = None,
    client: Any = None,
    model_id: str | None = None,
    region: str | None = None,
    tool_description: str | None = None,
    max_tokens: int = 2000,
    temperature: float = 0.0,
    max_attempts: int = 5,
    base_delay: float = 1.0,
    max_delay: float = 20.0,
    sleep: Callable[[float], None] = time.sleep,
    rng: random.Random | None = None,
) -> tuple[dict, Usage]:
    """Call Bedrock Converse with `json_schema` as a forced tool; return (tool input, Usage).

    Retries throttling / 5xx / transport errors with exponential backoff and jitter. Validation,
    access and other 4xx errors are raised at once as BedrockError (with .code).
    """
    model = resolve_model_id(model_id)
    request = build_request(
        prompt,
        json_schema,
        tool_name=tool_name,
        model_id=model,
        system=system,
        tool_description=tool_description,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    client = client if client is not None else get_client(region)
    rng = rng or random.Random()

    attempt = 0
    started = time.monotonic()
    while True:
        attempt += 1
        try:
            response = client.converse(**request)
            break
        except (ClientError, *_TRANSPORT_ERRORS) as exc:
            code = _error_code(exc) if isinstance(exc, ClientError) else type(exc).__name__
            if not _is_retryable(exc):
                raise BedrockError(f"Bedrock {code}: {exc}", code=code, attempts=attempt) from exc
            if attempt >= max_attempts:
                raise BedrockError(
                    f"Bedrock {code} after {attempt} attempts: {exc}", code=code, attempts=attempt
                ) from exc
            delay = backoff_delay(attempt - 1, base=base_delay, cap=max_delay, rng=rng)
            log.warning(
                "bedrock %s (attempt %d/%d), retrying in %.1fs", code, attempt, max_attempts, delay
            )
            sleep(delay)

    wall_ms = int((time.monotonic() - started) * 1000)
    raw_usage = response.get("usage", {})
    usage = Usage(
        input_tokens=int(raw_usage.get("inputTokens", 0)),
        output_tokens=int(raw_usage.get("outputTokens", 0)),
        latency_ms=int(response.get("metrics", {}).get("latencyMs", wall_ms)),
        model_id=model,
        attempts=attempt,
    )
    log.info(
        "bedrock tool=%s model=%s in=%d out=%d latency_ms=%d attempts=%d stop=%s",
        tool_name,
        model,
        usage.input_tokens,
        usage.output_tokens,
        usage.latency_ms,
        attempt,
        response.get("stopReason"),
    )
    try:
        data = extract_tool_input(response, tool_name)
    except StructuredOutputError as exc:
        exc.usage = usage  # tokens were still spent; callers can log them
        raise
    return data, usage


# ----------------------------------------------------------------------------- test double


class StubBedrockClient:
    """Offline stand-in for a bedrock-runtime client (tests, dry runs, A6 tests).

    `responder(request) -> dict | Exception` returns the tool input to send back (wrapped in a
    Converse-shaped response) or an exception to raise. `calls` records every request.
    """

    def __init__(
        self,
        responder: Callable[[dict], Any],
        *,
        input_tokens: int = 100,
        output_tokens: int = 50,
    ) -> None:
        self.responder = responder
        self.calls: list[dict] = []
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens

    def converse(self, **request: Any) -> dict:
        self.calls.append(request)
        result = self.responder(request)
        if isinstance(result, BaseException):
            raise result
        tool_name = request["toolConfig"]["toolChoice"]["tool"]["name"]
        return converse_response(tool_name, result, self.input_tokens, self.output_tokens)


def converse_response(
    tool_name: str, tool_input: dict, input_tokens: int = 100, output_tokens: int = 50
) -> dict:
    """A Converse API response carrying one toolUse block (same shape boto3 returns)."""
    return {
        "output": {
            "message": {
                "role": "assistant",
                "content": [
                    {
                        "toolUse": {
                            "toolUseId": "tooluse_stub",
                            "name": tool_name,
                            "input": tool_input,
                        }
                    }
                ],
            }
        },
        "stopReason": "tool_use",
        "usage": {
            "inputTokens": input_tokens,
            "outputTokens": output_tokens,
            "totalTokens": input_tokens + output_tokens,
        },
        "metrics": {"latencyMs": 1},
    }


def client_error(code: str, status: int = 400, operation: str = "Converse") -> ClientError:
    """Build a botocore ClientError like the ones Bedrock raises (for tests)."""
    return ClientError(
        {"Error": {"Code": code, "Message": code}, "ResponseMetadata": {"HTTPStatusCode": status}},
        operation,
    )
