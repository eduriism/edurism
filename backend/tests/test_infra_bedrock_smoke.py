"""Offline tests for scripts/bedrock_smoke.py (botocore Stubber, no network, fake credentials)."""

from __future__ import annotations

from collections.abc import Iterator

import boto3
import pytest
from botocore.stub import Stubber

from scripts import bedrock_smoke as smoke

MODEL_ID = "eu.anthropic.claude-test-v1:0"


@pytest.fixture
def stubbed() -> Iterator[tuple[object, Stubber]]:
    client = boto3.client(
        "bedrock-runtime",
        region_name="eu-central-1",
        aws_access_key_id="testing",
        aws_secret_access_key="testing",
    )
    with Stubber(client) as stubber:
        yield client, stubber
        stubber.assert_no_pending_responses()


def ok_response(tool_input: dict) -> dict:
    return {
        "output": {
            "message": {
                "role": "assistant",
                "content": [
                    {
                        "toolUse": {
                            "toolUseId": "tooluse_1",
                            "name": smoke.TOOL_NAME,
                            "input": tool_input,
                        }
                    }
                ],
            }
        },
        "stopReason": "tool_use",
        "usage": {"inputTokens": 120, "outputTokens": 15, "totalTokens": 135},
        "metrics": {"latencyMs": 400},
    }


def test_request_forces_the_single_tool_with_schema() -> None:
    req = smoke.build_request(MODEL_ID)
    assert req["modelId"] == MODEL_ID
    tools = req["toolConfig"]["tools"]
    assert len(tools) == 1
    spec = tools[0]["toolSpec"]
    assert spec["name"] == smoke.TOOL_NAME
    assert spec["inputSchema"] == {"json": smoke.INPUT_SCHEMA}
    assert spec["inputSchema"]["json"]["required"] == ["ok"]
    assert req["toolConfig"]["toolChoice"] == {"tool": {"name": smoke.TOOL_NAME}}


def test_success_sends_exact_request(stubbed, capsys) -> None:
    client, stubber = stubbed
    # Stubber also validates the request against the real botocore Converse model.
    stubber.add_response(
        "converse", ok_response({"ok": True}), expected_params=smoke.build_request(MODEL_ID)
    )
    code = smoke.main(["--model-id", MODEL_ID, "--region", "eu-central-1"], client=client)
    assert code == smoke.EXIT_OK
    out = capsys.readouterr().out
    assert "Bedrock smoke test OK" in out
    assert '"input_tokens": 120' in out


def test_wrong_tool_input_fails(stubbed, capsys) -> None:
    client, stubber = stubbed
    stubber.add_response("converse", ok_response({"ok": False}))
    code = smoke.main(["--model-id", MODEL_ID, "--region", "eu-central-1"], client=client)
    assert code == smoke.EXIT_BEDROCK
    assert "Expected tool input" in capsys.readouterr().err


def test_text_answer_without_tool_call_fails(stubbed, capsys) -> None:
    client, stubber = stubbed
    response = ok_response({"ok": True})
    response["output"]["message"]["content"] = [{"text": "ok"}]
    response["stopReason"] = "end_turn"
    stubber.add_response("converse", response)
    code = smoke.main(["--model-id", MODEL_ID, "--region", "eu-central-1"], client=client)
    assert code == smoke.EXIT_BEDROCK
    assert "without a report_ok tool call" in capsys.readouterr().err


def test_access_denied_explains_model_access(stubbed, capsys) -> None:
    client, stubber = stubbed
    stubber.add_client_error(
        "converse",
        service_error_code="AccessDeniedException",
        service_message="You don't have access to the model with the specified model ID.",
        http_status_code=403,
    )
    code = smoke.main(["--model-id", MODEL_ID, "--region", "eu-central-1"], client=client)
    assert code == smoke.EXIT_BEDROCK
    err = capsys.readouterr().err
    assert "AccessDeniedException" in err
    assert "Model access" in err


def test_invalid_model_id_explains_region_and_id(stubbed, capsys) -> None:
    client, stubber = stubbed
    stubber.add_client_error(
        "converse",
        service_error_code="ValidationException",
        service_message="The provided model identifier is invalid.",
        http_status_code=400,
    )
    code = smoke.main(["--model-id", MODEL_ID, "--region", "eu-central-1"], client=client)
    assert code == smoke.EXIT_BEDROCK
    assert "eu. inference profile ID" in capsys.readouterr().err


def test_missing_model_id_is_config_error(monkeypatch, capsys) -> None:
    monkeypatch.delenv("BEDROCK_MODEL_ID", raising=False)
    assert smoke.main(["--region", "eu-central-1"], client=object()) == smoke.EXIT_CONFIG
    assert "No model ID" in capsys.readouterr().err


def test_eu_profile_outside_eu_region_is_config_error(capsys) -> None:
    code = smoke.main(["--model-id", MODEL_ID, "--region", "us-east-1"], client=object())
    assert code == smoke.EXIT_CONFIG
    assert "Wrong region" in capsys.readouterr().err


def test_settings_come_from_env(monkeypatch, stubbed) -> None:
    client, stubber = stubbed
    monkeypatch.setenv("BEDROCK_MODEL_ID", MODEL_ID)
    monkeypatch.setenv("AWS_REGION", "eu-central-1")
    stubber.add_response(
        "converse", ok_response({"ok": True}), expected_params=smoke.build_request(MODEL_ID)
    )
    assert smoke.main([], client=client) == smoke.EXIT_OK


def test_no_credentials_is_config_error(monkeypatch, capsys) -> None:
    for var in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "AWS_PROFILE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", "nonexistent-credentials")
    monkeypatch.setenv("AWS_CONFIG_FILE", "nonexistent-config")
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    monkeypatch.setattr(boto3.Session, "get_credentials", lambda self: None)
    code = smoke.main(["--model-id", MODEL_ID, "--region", "eu-central-1"])
    assert code == smoke.EXIT_CONFIG
    assert "No AWS credentials found" in capsys.readouterr().err


def test_unknown_profile_is_config_error(monkeypatch, capsys) -> None:
    monkeypatch.setenv("AWS_CONFIG_FILE", "nonexistent-config")
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", "nonexistent-credentials")
    code = smoke.main(
        ["--model-id", MODEL_ID, "--region", "eu-central-1", "--profile", "no-such-profile"]
    )
    assert code == smoke.EXIT_CONFIG
    assert "profile 'no-such-profile' not found" in capsys.readouterr().err
