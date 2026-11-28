"""pipeline.bedrock: forced-tool Converse requests, retries, usage. No network, no AWS."""

import random
from pathlib import Path

import boto3
import pytest
from botocore.exceptions import EndpointConnectionError
from botocore.stub import Stubber

from pipeline import bedrock
from pipeline.bedrock import (
    BedrockConfigError,
    BedrockError,
    StructuredOutputError,
    StubBedrockClient,
    Usage,
    client_error,
    converse_response,
    converse_structured,
)

SCHEMA = {
    "type": "object",
    "required": ["ok"],
    "properties": {"ok": {"type": "boolean"}},
}
MODEL = "eu.example.model-v1:0"


def call(client, **kw):
    kw.setdefault("tool_name", "submit_ok")
    kw.setdefault("model_id", MODEL)
    kw.setdefault("sleep", lambda s: None)
    return converse_structured("Say ok.", SCHEMA, client=client, **kw)


def test_request_forces_the_one_tool_and_returns_its_input():
    client = StubBedrockClient(lambda req: {"ok": True}, input_tokens=321, output_tokens=12)
    data, usage = call(client, system="Be brief.", max_tokens=500, temperature=0.3)

    assert data == {"ok": True}
    assert isinstance(usage, Usage)
    assert (usage.input_tokens, usage.output_tokens, usage.total_tokens) == (321, 12, 333)
    assert usage.model_id == MODEL and usage.attempts == 1

    (req,) = client.calls
    assert req["modelId"] == MODEL
    assert req["messages"] == [{"role": "user", "content": [{"text": "Say ok."}]}]
    assert req["system"] == [{"text": "Be brief."}]
    tools = req["toolConfig"]["tools"]
    assert len(tools) == 1
    spec = tools[0]["toolSpec"]
    assert spec["name"] == "submit_ok"
    assert spec["inputSchema"] == {"json": SCHEMA}
    assert req["toolConfig"]["toolChoice"] == {"tool": {"name": "submit_ok"}}
    assert req["inferenceConfig"] == {"maxTokens": 500, "temperature": 0.3}


def test_no_system_block_when_no_system_prompt():
    client = StubBedrockClient(lambda req: {"ok": True})
    call(client)
    assert "system" not in client.calls[0]


def test_request_shape_is_valid_for_the_real_botocore_converse_model():
    """botocore's Stubber validates params and response against the bedrock-runtime model."""
    client = boto3.client(
        "bedrock-runtime",
        region_name="eu-central-1",
        aws_access_key_id="testing",
        aws_secret_access_key="testing",
    )
    request = bedrock.build_request(
        "Say ok.", SCHEMA, tool_name="submit_ok", model_id=MODEL, system="Be brief."
    )
    with Stubber(client) as stub:
        stub.add_response("converse", converse_response("submit_ok", {"ok": True}), request)
        data, usage = call(client, system="Be brief.", max_tokens=2000, temperature=0.0)
        stub.assert_no_pending_responses()
    assert data == {"ok": True}
    assert usage.input_tokens == 100


def test_retries_throttling_then_succeeds():
    replies = [
        client_error("ThrottlingException", 429),
        client_error("ServiceUnavailableException", 503),
        {"ok": True},
    ]
    client = StubBedrockClient(lambda req: replies.pop(0))
    sleeps: list[float] = []
    data, usage = call(client, sleep=sleeps.append, rng=random.Random(1), base_delay=1.0)

    assert data == {"ok": True}
    assert usage.attempts == 3
    assert len(client.calls) == 3
    assert len(sleeps) == 2
    assert 0 <= sleeps[0] <= 1.0 and 0 <= sleeps[1] <= 2.0  # full jitter, exponential cap


@pytest.mark.parametrize(
    "code", ["ModelNotReadyException", "InternalServerException", "ThrottlingException"]
)
def test_retryable_codes(code):
    replies = [client_error(code, 500), {"ok": True}]
    client = StubBedrockClient(lambda req: replies.pop(0))
    _, usage = call(client)
    assert usage.attempts == 2


def test_retries_transport_errors():
    replies = [EndpointConnectionError(endpoint_url="https://example.invalid"), {"ok": True}]
    client = StubBedrockClient(lambda req: replies.pop(0))
    _, usage = call(client)
    assert usage.attempts == 2


@pytest.mark.parametrize("code", ["ValidationException", "AccessDeniedException"])
def test_no_retry_on_client_errors(code):
    client = StubBedrockClient(lambda req: client_error(code, 400))
    sleeps: list[float] = []
    with pytest.raises(BedrockError) as info:
        call(client, sleep=sleeps.append)
    assert info.value.code == code
    assert info.value.attempts == 1
    assert len(client.calls) == 1
    assert sleeps == []


def test_gives_up_after_max_attempts():
    client = StubBedrockClient(lambda req: client_error("ThrottlingException", 429))
    with pytest.raises(BedrockError) as info:
        call(client, max_attempts=3)
    assert info.value.code == "ThrottlingException"
    assert len(client.calls) == 3


def test_reply_without_the_tool_call_is_a_structured_output_error():
    class TextOnly:
        def converse(self, **req):
            return {
                "output": {"message": {"role": "assistant", "content": [{"text": "ok"}]}},
                "stopReason": "end_turn",
                "usage": {"inputTokens": 5, "outputTokens": 1, "totalTokens": 6},
                "metrics": {"latencyMs": 3},
            }

    with pytest.raises(StructuredOutputError) as info:
        call(TextOnly())
    assert info.value.usage is not None and info.value.usage.input_tokens == 5


def test_truncated_reply_is_reported():
    with pytest.raises(StructuredOutputError, match="maxTokens"):
        bedrock.extract_tool_input(
            {"output": {"message": {"content": []}}, "stopReason": "max_tokens"}, "submit_ok"
        )


def test_model_id_is_required(monkeypatch):
    monkeypatch.delenv("BEDROCK_MODEL_ID", raising=False)
    client = StubBedrockClient(lambda req: {"ok": True})
    with pytest.raises(BedrockConfigError, match="BEDROCK_MODEL_ID"):
        converse_structured("x", SCHEMA, tool_name="t", client=client)
    assert client.calls == []


def test_model_id_and_region_from_env(monkeypatch):
    monkeypatch.setenv("BEDROCK_MODEL_ID", "eu.from-env")
    monkeypatch.delenv("AWS_REGION", raising=False)
    assert bedrock.resolve_model_id() == "eu.from-env"
    assert bedrock.resolve_model_id("explicit") == "explicit"
    assert bedrock.resolve_region() == "eu-west-1"
    monkeypatch.setenv("AWS_REGION", "eu-central-1")
    assert bedrock.resolve_region() == "eu-central-1"
    assert bedrock.resolve_region("us-east-1") == "us-east-1"


def test_bedrock_module_stays_lambda_friendly():
    """A6 imports this from the Lambda: no sympy/jsonschema imports in bedrock.py."""
    source = Path(bedrock.__file__).read_text(encoding="utf-8")
    assert "import sympy" not in source and "jsonschema" not in source


def test_temperature_is_left_out_for_claude_generation_5_and_later():
    from pipeline.bedrock import build_request, supports_temperature

    claude5 = (
        "eu.anthropic.claude-haiku-5-5",
        "eu.anthropic.claude-sonnet-5",
        "eu.anthropic.claude-opus-5-5",
    )
    for model in claude5:
        assert not supports_temperature(model)
        req = build_request("x", SCHEMA, tool_name="t", model_id=model, temperature=0.7)
        assert req["inferenceConfig"] == {"maxTokens": 2000}
    for model in (MODEL, "eu.amazon.nova-pro-v1:0", "eu.anthropic.claude-sonnet-4-5-20250929-v1:0"):
        assert supports_temperature(model)
        req = build_request("x", SCHEMA, tool_name="t", model_id=model, temperature=0.7)
        assert req["inferenceConfig"] == {"maxTokens": 2000, "temperature": 0.7}
