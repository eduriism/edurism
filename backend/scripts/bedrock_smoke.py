"""Bedrock smoke test: one Converse call with a forced tool that must return {"ok": true}.

Run from backend/ once AWS credentials are configured (docs/DEPLOY.md, step 4):

    python -m scripts.bedrock_smoke --profile edurism --model-id eu.anthropic.claude-...

Settings come from arguments first, then environment variables:
    --model-id  BEDROCK_MODEL_ID        (required; the EU inference profile ID from the console)
    --region    AWS_REGION / AWS_DEFAULT_REGION   (default eu-central-1)
    --profile   AWS_PROFILE             (optional; default credential chain otherwise)

Exit codes: 0 = Bedrock answered {"ok": true}; 1 = Bedrock call failed or answered wrongly;
2 = local configuration problem (missing model id, credentials, profile, wrong region).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from typing import Any

DEFAULT_REGION = "eu-central-1"
TOOL_NAME = "report_ok"
INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"ok": {"type": "boolean", "description": "Always true."}},
    "required": ["ok"],
    "additionalProperties": False,
}
PROMPT = f"This is a connectivity test. Call the {TOOL_NAME} tool with ok set to true."

EXIT_OK = 0
EXIT_BEDROCK = 1
EXIT_CONFIG = 2


class SmokeError(Exception):
    """A failure with a human-readable explanation and an exit code."""

    def __init__(self, message: str, exit_code: int = EXIT_BEDROCK) -> None:
        super().__init__(message)
        self.exit_code = exit_code


def build_request(model_id: str) -> dict[str, Any]:
    """Converse request that forces the model to call our single tool."""
    req: dict[str, Any] = {
        "modelId": model_id,
        "messages": [{"role": "user", "content": [{"text": PROMPT}]}],
        "toolConfig": {
            "tools": [
                {
                    "toolSpec": {
                        "name": TOOL_NAME,
                        "description": "Report that the connectivity test worked.",
                        "inputSchema": {"json": INPUT_SCHEMA},
                    }
                }
            ],
            "toolChoice": {"tool": {"name": TOOL_NAME}},
        },
        "inferenceConfig": {"maxTokens": 64},
    }
    # Claude generation 5+ rejects `temperature`.
    # Same rule as pipeline.bedrock.supports_temperature.
    if not re.search(r"anthropic\.claude-(?:opus|sonnet|haiku)-(?:[5-9]|\d{2,})", model_id):
        req["inferenceConfig"]["temperature"] = 0
    return req


def extract_tool_input(response: dict[str, Any]) -> dict[str, Any]:
    """Return the input of the forced tool call, or raise SmokeError."""
    content = response.get("output", {}).get("message", {}).get("content", [])
    for block in content:
        tool_use = block.get("toolUse")
        if tool_use and tool_use.get("name") == TOOL_NAME:
            tool_input = tool_use.get("input")
            if isinstance(tool_input, dict):
                return tool_input
    raise SmokeError(
        f"Bedrock answered, but without a {TOOL_NAME} tool call "
        f"(stopReason={response.get('stopReason')!r}). Raw content: {json.dumps(content)[:500]}"
    )


def explain_client_error(error: Exception, model_id: str, region: str) -> SmokeError:
    """Map a botocore ClientError to an actionable message."""
    err = getattr(error, "response", {}).get("Error", {})
    code = err.get("Code", "Unknown")
    message = err.get("Message", str(error))
    hints = {
        "AccessDeniedException": (
            "Access denied. Either model access is not enabled for this model in "
            f"{region} (Bedrock console -> Model access), or these credentials lack "
            "bedrock:InvokeModel on the inference profile and its foundation models."
        ),
        "ResourceNotFoundException": (
            f"Model or inference profile {model_id!r} not found in {region}. "
            "Copy the exact eu. inference profile ID from the console."
        ),
        "ValidationException": (
            f"Bedrock rejected the request. Usually the model ID {model_id!r} is wrong or not "
            f"available in {region} (use the eu. inference profile ID, region eu-central-1)."
        ),
        "UnrecognizedClientException": "The access key is invalid. Re-run aws configure.",
        "InvalidSignatureException": "The secret key is wrong. Re-run aws configure.",
        "ExpiredTokenException": (
            "The session token expired. Paste fresh credentials (incl. aws_session_token)."
        ),
        "ThrottlingException": "Throttled by Bedrock. Wait a minute and retry.",
        "ServiceQuotaExceededException": "Bedrock quota exceeded. Wait and retry.",
        "ModelNotReadyException": "The model is not ready yet. Retry in a minute.",
    }
    hint = hints.get(code, "Unexpected Bedrock error.")
    return SmokeError(f"{code}: {message}\n-> {hint}", EXIT_BEDROCK)


def run_smoke(client: Any, model_id: str, region: str) -> dict[str, Any]:
    """Do the Converse call. Return a small summary dict or raise SmokeError."""
    from botocore.exceptions import ClientError, EndpointConnectionError

    started = time.perf_counter()
    try:
        response = client.converse(**build_request(model_id))
    except ClientError as exc:
        raise explain_client_error(exc, model_id, region) from exc
    except EndpointConnectionError as exc:
        raise SmokeError(
            f"Could not reach the Bedrock endpoint in {region!r}: {exc}. "
            "Check the region name and your network.",
            EXIT_CONFIG,
        ) from exc
    latency_ms = round((time.perf_counter() - started) * 1000)

    tool_input = extract_tool_input(response)
    if tool_input != {"ok": True}:
        raise SmokeError(f"Expected tool input {{'ok': true}}, got {json.dumps(tool_input)}")
    usage = response.get("usage", {})
    return {
        "ok": True,
        "model_id": model_id,
        "region": region,
        "latency_ms": latency_ms,
        "input_tokens": usage.get("inputTokens"),
        "output_tokens": usage.get("outputTokens"),
    }


def check_config(model_id: str | None, region: str) -> str:
    """Validate settings before any AWS call. Return the model id."""
    if not model_id:
        raise SmokeError(
            "No model ID. Pass --model-id or set BEDROCK_MODEL_ID to the EU inference profile "
            "ID (starts with 'eu.') copied from the Bedrock console.",
            EXIT_CONFIG,
        )
    if model_id.startswith("eu.") and not region.startswith("eu-"):
        raise SmokeError(
            f"Wrong region: {model_id!r} is an EU inference profile, but region is {region!r}. "
            "Use --region eu-central-1.",
            EXIT_CONFIG,
        )
    return model_id


def make_client(region: str, profile: str | None) -> Any:
    """Create a bedrock-runtime client, failing clearly when credentials are missing."""
    import boto3
    from botocore.exceptions import ProfileNotFound

    try:
        session = boto3.Session(profile_name=profile, region_name=region)
    except ProfileNotFound as exc:
        raise SmokeError(
            f"AWS profile {profile!r} not found. Run: aws configure --profile {profile}",
            EXIT_CONFIG,
        ) from exc
    if session.get_credentials() is None:
        raise SmokeError(
            "No AWS credentials found. Run `aws configure --profile edurism` and pass "
            "--profile edurism (or set AWS_PROFILE).",
            EXIT_CONFIG,
        )
    return session.client("bedrock-runtime", region_name=region)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--model-id", default=os.environ.get("BEDROCK_MODEL_ID"))
    parser.add_argument(
        "--region",
        default=os.environ.get("AWS_REGION")
        or os.environ.get("AWS_DEFAULT_REGION")
        or DEFAULT_REGION,
    )
    parser.add_argument("--profile", default=os.environ.get("AWS_PROFILE"))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None, client: Any = None) -> int:
    """Entry point. `client` can be injected (tests); otherwise one is built from the settings."""
    args = parse_args(argv)
    try:
        model_id = check_config(args.model_id, args.region)
        if client is None:
            client = make_client(args.region, args.profile)
        summary = run_smoke(client, model_id, args.region)
    except SmokeError as exc:
        print(f"Bedrock smoke test FAILED\n{exc}", file=sys.stderr)
        return exc.exit_code
    except Exception as exc:  # NoCredentialsError, PartialCredentialsError, ...
        name = type(exc).__name__
        code = EXIT_CONFIG if "Credentials" in name else EXIT_BEDROCK
        print(f"Bedrock smoke test FAILED\n{name}: {exc}", file=sys.stderr)
        return code
    print("Bedrock smoke test OK " + json.dumps(summary))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
