"""app.live_translator: DynamoDB cache + Bedrock + validation, all stubbed (no network, no AWS)."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterator
from typing import Any

import boto3
import pytest
from botocore.exceptions import EndpointConnectionError
from botocore.stub import ANY, Stubber
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app.live_translator as lt
from app.config import Settings
from app.content_store import ContentStore, KeyTerm, TextItem
from app.live_translator import (
    MAX_TOKENS,
    MAX_TOKENS_RETRY,
    REJECTION_TTL_S,
    CachedBedrockTranslator,
    live_source_hash,
)
from app.translator import (
    TranslationRejected,
    TranslationThrottled,
    TranslationUnavailable,
    UnavailableTranslator,
    UnsupportedLanguage,
    _live_translator,
    get_translator,
)
from pipeline.bedrock import StubBedrockClient, client_error
from pipeline.common import load_prompt

TABLE = "team-translations"
MODEL = "eu.anthropic.claude-haiku-5-5"
EN = "Calculate $\\frac{1}{3} + \\frac{1}{4}$ using the denominator 12."
UK = "Обчисли $\\frac{1}{3} + \\frac{1}{4}$, використовуючи знаменник 12."
UK_BAD = "Обчисли $\\frac{1}{3} + \\frac{1}{4}$, використовуючи знаменник 13."
HASH = live_source_hash(EN, {"denominator": "denominator"}, "7/12", MODEL)


def tool_input(text: str = UK, lang: str = "uk", term: str = "знаменник") -> dict:
    return {
        "translations": [
            {"lang": lang, "text": text, "key_terms": [{"id": "denominator", "text": term}]}
        ]
    }


class FakeDynamo:
    """Just enough of the low-level DynamoDB client: get_item / put_item with our condition."""

    def __init__(self) -> None:
        self.items: dict[str, dict] = {}
        self.calls: list[tuple[str, dict]] = []
        self.get_error: Exception | None = None
        self.put_error: Exception | None = None
        self.concurrent_item: dict | None = None  # written "by another request" before our put

    def get_item(self, **kw: Any) -> dict:
        self.calls.append(("get_item", kw))
        if self.get_error:
            raise self.get_error
        item = self.items.get(kw["Key"]["pk"]["S"])
        return {"Item": item} if item else {}

    def put_item(self, **kw: Any) -> dict:
        self.calls.append(("put_item", kw))
        if self.put_error:
            raise self.put_error
        pk = kw["Item"]["pk"]["S"]
        if self.concurrent_item is not None:
            self.items[pk] = self.concurrent_item
        existing = self.items.get(pk)
        # attribute_not_exists(pk) OR source_hash <> :h OR attribute_exists(status)
        assert kw["ExpressionAttributeNames"] == {"#st": "status"}
        if (
            existing
            and existing["source_hash"]["S"] == kw["ExpressionAttributeValues"][":h"]["S"]
            and "status" not in existing
        ):
            raise client_error("ConditionalCheckFailedException", 400, "PutItem")
        self.items[pk] = kw["Item"]
        return {}


def stored_item(text: str, h: str = HASH, pk: str = "frac_add_1#uk") -> dict:
    return {
        "pk": {"S": pk},
        "lang": {"S": pk.split("#")[1]},
        "text": {"S": text},
        "key_terms": {"L": [{"M": {"id": {"S": "denominator"}, "text": {"S": "знаменник"}}}]},
        "source_hash": {"S": h},
        "model_id": {"S": MODEL},
        "created_at": {"S": "2026-11-28T10:00:00+00:00"},
        "translation_status": {"S": "machine"},
    }


class Clock:
    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


WALL = 1_800_000_000.0  # epoch seconds used as "now" for the negative cache


@pytest.fixture
def item(app_content: dict) -> TextItem:
    found = ContentStore(app_content).text_item("frac_add_1")
    assert found is not None and found.answer == "7/12"
    return found


@pytest.fixture
def dynamo() -> FakeDynamo:
    return FakeDynamo()


Responder = Callable[[dict], Any]


def make(dynamo: Any, responder: Responder, clock: Clock | None = None, wall: Clock | None = None):
    bedrock = StubBedrockClient(responder)
    translator = CachedBedrockTranslator(
        table=TABLE,
        model_id=MODEL,
        region="eu-west-1",
        bedrock_client=bedrock,
        dynamodb_client=dynamo,
        clock=clock or Clock(),
        wall_clock=wall or Clock(WALL),
    )
    return translator, bedrock


@pytest.fixture
def translate_log() -> Iterator[list[dict]]:
    lines: list[dict] = []

    class Collect(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            lines.append(json.loads(record.getMessage()))

    handler = Collect()
    logger = logging.getLogger("edurism.translate")
    logger.addHandler(handler)
    yield lines
    logger.removeHandler(handler)


# --------------------------------------------------------------------------- cache


def test_miss_translates_stores_and_then_hits(item: TextItem, dynamo: FakeDynamo) -> None:
    translator, bedrock = make(dynamo, lambda req: tool_input())
    first = translator.translate(item, "uk")
    assert first.cached is False
    assert first.lang == "uk"
    assert first.text == UK
    assert [(t.id, t.text) for t in first.key_terms] == [("denominator", "знаменник")]
    assert first.translation_status == "machine"
    assert len(bedrock.calls) == 1

    stored = dynamo.items["frac_add_1#uk"]
    assert stored["source_hash"] == {"S": HASH}
    assert stored["text"] == {"S": UK}
    assert stored["lang"] == {"S": "uk"}
    assert stored["translation_status"] == {"S": "machine"}
    assert stored["model_id"] == {"S": MODEL}
    assert stored["created_at"]["S"].endswith("+00:00")
    put = next(kw for name, kw in dynamo.calls if name == "put_item")
    assert put["ConditionExpression"] == (
        "attribute_not_exists(pk) OR source_hash <> :h OR attribute_exists(#st)"
    )
    assert put["ExpressionAttributeValues"] == {":h": {"S": HASH}}

    second = translator.translate(item, "uk")
    assert second.cached is True
    assert second.text == UK
    assert len(bedrock.calls) == 1  # served from the cache


def test_cache_hit_never_calls_bedrock(item: TextItem, dynamo: FakeDynamo) -> None:
    dynamo.items["frac_add_1#uk"] = stored_item("Кешований текст 12 $\\frac{1}{3} + \\frac{1}{4}$")
    translator, bedrock = make(dynamo, lambda req: pytest.fail("Bedrock must not be called"))
    result = translator.translate(item, "uk")
    assert result.cached is True
    assert result.text.startswith("Кешований")
    assert bedrock.calls == []


def test_stale_source_hash_is_translated_again(item: TextItem, dynamo: FakeDynamo) -> None:
    dynamo.items["frac_add_1#uk"] = stored_item("old text", h="0" * 16)
    translator, bedrock = make(dynamo, lambda req: tool_input())
    result = translator.translate(item, "uk")
    assert result.cached is False
    assert result.text == UK
    assert len(bedrock.calls) == 1
    assert dynamo.items["frac_add_1#uk"]["source_hash"] == {"S": HASH}


def test_conditional_put_race_returns_the_stored_winner(item: TextItem, dynamo: FakeDynamo) -> None:
    winner = "Обчисли $\\frac{1}{3} + \\frac{1}{4}$ зі знаменником 12."
    dynamo.concurrent_item = stored_item(winner)
    translator, _ = make(dynamo, lambda req: tool_input())
    result = translator.translate(item, "uk")
    assert result.cached is True
    assert result.text == winner
    reads = [kw for name, kw in dynamo.calls if name == "get_item"]
    assert reads[-1]["ConsistentRead"] is True


def test_dynamodb_errors_degrade_to_uncached(item: TextItem, dynamo: FakeDynamo) -> None:
    dynamo.get_error = client_error("ProvisionedThroughputExceededException", 400, "GetItem")
    dynamo.put_error = EndpointConnectionError(endpoint_url="https://dynamodb.example")
    translator, bedrock = make(dynamo, lambda req: tool_input())
    result = translator.translate(item, "uk")
    assert result.cached is False
    assert result.text == UK
    assert len(bedrock.calls) == 1


def test_malformed_cache_item_is_a_miss(item: TextItem, dynamo: FakeDynamo) -> None:
    dynamo.items["frac_add_1#uk"] = {"pk": {"S": "frac_add_1#uk"}, "source_hash": {"S": HASH}}
    translator, bedrock = make(dynamo, lambda req: tool_input())
    result = translator.translate(item, "uk")
    assert result.text == UK
    assert result.cached is False
    assert len(bedrock.calls) == 1


# --------------------------------------------------------------------------- language handling


def test_response_lang_echoes_the_request_exactly(item: TextItem, dynamo: FakeDynamo) -> None:
    pt = "Calcule $\\frac{1}{3} + \\frac{1}{4}$ usando o denominador 12."
    # the model answers with the base code; that is accepted, but we echo "pt-BR"
    translator, _ = make(dynamo, lambda req: tool_input(pt, lang="pt", term="denominador"))
    result = translator.translate(item, "pt-BR")
    assert result.lang == "pt-BR"
    assert "frac_add_1#pt" in dynamo.items  # cached under the base language
    assert translator.translate(item, "pt-BR").lang == "pt-BR"  # cache hit echoes it too


def test_persian_digits_are_normalized_and_accepted(item: TextItem, dynamo: FakeDynamo) -> None:
    # The model sometimes writes ۱۲ instead of 12; same number, so accept and store ASCII digits.
    fa = "$\\frac{1}{3} + \\frac{1}{4}$ را با مخرج ۱۲ حساب کنید."
    translator, bedrock = make(dynamo, lambda req: tool_input(fa, lang="fa", term="مخرج"))
    result = translator.translate(item, "fa")
    assert result.cached is False
    assert "12" in result.text and "۱۲" not in result.text
    assert len(bedrock.calls) == 1  # no retry needed
    assert "12" in dynamo.items["frac_add_1#fa"]["text"]["S"]


def test_regional_tags_share_the_base_language_cache(item: TextItem, dynamo: FakeDynamo) -> None:
    # Arbitrary subtags must not mint new cache keys (each would cost a Bedrock call).
    translator, bedrock = make(dynamo, lambda req: tool_input())
    assert translator.translate(item, "uk").cached is False
    for tag in ("uk-ZZ", "uk-UA", "uk-x1"):
        result = translator.translate(item, tag)
        assert result.cached is True
        assert result.lang == tag
    assert len(bedrock.calls) == 1
    assert list(dynamo.items) == ["frac_add_1#uk"]


def test_unsupported_language_is_refused_before_aws(item: TextItem) -> None:
    dynamo = FakeDynamo()
    translator, bedrock = make(dynamo, lambda req: tool_input())
    with pytest.raises(UnsupportedLanguage) as exc:
        translator.translate(item, "xx")
    assert exc.value.status_code == 400
    assert dynamo.calls == [] and bedrock.calls == []


def test_item_without_english_source_is_unavailable(dynamo: FakeDynamo) -> None:
    item = TextItem("q", "question", "c", {"de": "Text 1"}, (), {}, "1")
    translator, bedrock = make(dynamo, lambda req: tool_input())
    with pytest.raises(TranslationUnavailable):
        translator.translate(item, "uk")
    item = TextItem("q", "question", "c", {"en": "Text 1"}, (KeyTerm("t", {"de": "T"}),), {}, "1")
    with pytest.raises(TranslationUnavailable):
        translator.translate(item, "uk")
    assert bedrock.calls == []


def test_prompt_is_one_target_with_its_number_rule(item: TextItem, dynamo: FakeDynamo) -> None:
    translator, bedrock = make(dynamo, lambda req: tool_input())
    translator.translate(item, "uk")
    request = bedrock.calls[0]
    assert request["modelId"] == MODEL
    assert request["system"] == [{"text": load_prompt("translate_system.txt")}]
    assert request["inferenceConfig"] == {"maxTokens": MAX_TOKENS}  # no temperature on Claude 5
    prompt = request["messages"][0]["content"][0]["text"]
    assert "into: Ukrainian (uk)." in prompt
    assert EN in prompt
    assert "- denominator: denominator" in prompt
    assert "a comma (,) as the decimal separator" in prompt
    assert "digits 0-9" in prompt
    assert "rejected" not in prompt


# --------------------------------------------------------------------------- validation + retry


def test_rejected_twice_is_422_and_only_a_rejection_is_stored(
    item: TextItem, dynamo: FakeDynamo
) -> None:
    translator, bedrock = make(dynamo, lambda req: tool_input(UK_BAD))
    with pytest.raises(TranslationRejected) as exc:
        translator.translate(item, "uk")
    assert exc.value.status_code == 422
    assert len(bedrock.calls) == 2
    retry_prompt = bedrock.calls[1]["messages"][0]["content"][0]["text"]
    assert "Your previous translation was rejected" in retry_prompt
    assert "- uk: numbers" in retry_prompt
    assert dynamo.items == {
        "frac_add_1#uk": {
            "pk": {"S": "frac_add_1#uk"},
            "source_hash": {"S": HASH},
            "status": {"S": "rejected"},
            "expires_at": {"N": str(int(WALL) + REJECTION_TTL_S)},
        }
    }


def test_retry_with_feedback_can_fix_it(item: TextItem, dynamo: FakeDynamo) -> None:
    answers = iter([tool_input(UK_BAD), tool_input(UK)])
    translator, bedrock = make(dynamo, lambda req: next(answers))
    result = translator.translate(item, "uk")
    assert result.text == UK and result.cached is False
    assert len(bedrock.calls) == 2
    assert "frac_add_1#uk" in dynamo.items


def test_answer_leak_is_rejected(item: TextItem, dynamo: FakeDynamo) -> None:
    leaked = UK + " Відповідь: 7/12."
    translator, _ = make(dynamo, lambda req: tool_input(leaked))
    with pytest.raises(TranslationRejected):
        translator.translate(item, "uk")


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"translations": "uk"},
        {"translations": []},
        {"translations": [{"lang": "de", "text": UK, "key_terms": []}]},
        {"translations": [{"lang": "uk", "text": "", "key_terms": []}]},
        {"translations": [{"lang": "uk", "text": UK * 20, "key_terms": []}]},
        {"translations": [{"lang": "uk", "text": UK}]},
        {"translations": [{"lang": "uk", "text": UK, "key_terms": [{"id": "denominator"}]}]},
        {"translations": [{"lang": "uk", "text": UK, "key_terms": [{"id": 1, "text": "x"}]}]},
        {
            "translations": [
                {"lang": "uk", "text": UK, "key_terms": [{"id": "denominator", "text": "x" * 61}]}
            ]
        },
    ],
)
def test_malformed_tool_input_is_rejected(item: TextItem, dynamo: FakeDynamo, bad: dict) -> None:
    translator, bedrock = make(dynamo, lambda req: bad)
    with pytest.raises(TranslationRejected):
        translator.translate(item, "uk")
    assert len(bedrock.calls) == 2


@pytest.mark.parametrize(
    ("first_call_s", "calls"),
    [(lt.DEADLINE_S - lt.CALL_BUDGET_S, 2), (lt.DEADLINE_S - lt.CALL_BUDGET_S + 0.5, 1)],
)
def test_retry_only_when_it_fits_before_the_deadline(
    item: TextItem, dynamo: FakeDynamo, translate_log: list[dict], first_call_s: float, calls: int
) -> None:
    clock = Clock()

    def slow_bad(req: dict) -> dict:
        clock.now += first_call_s
        return tool_input(UK_BAD)

    translator, bedrock = make(dynamo, slow_bad, clock)
    with pytest.raises(TranslationRejected):
        translator.translate(item, "uk")
    assert len(bedrock.calls) == calls
    assert ("retry_skipped" in translate_log[-1]) is (calls == 1)


def test_race_read_is_skipped_near_the_deadline(item: TextItem, dynamo: FakeDynamo) -> None:
    clock = Clock()
    dynamo.concurrent_item = stored_item("winner 12 $\\frac{1}{3} + \\frac{1}{4}$")

    def slow_good(req: dict) -> dict:
        clock.now += lt.DEADLINE_S - 1
        return tool_input()

    translator, _ = make(dynamo, slow_good, clock)
    result = translator.translate(item, "uk")
    assert result.text == UK and result.cached is False  # our own fresh text, no extra read
    assert [name for name, _ in dynamo.calls] == ["get_item", "put_item"]


# --------------------------------------------------------------------------- negative cache


def test_rejected_pair_is_not_sent_to_bedrock_again(item: TextItem, dynamo: FakeDynamo) -> None:
    translator, bedrock = make(dynamo, lambda req: tool_input(UK_BAD))
    with pytest.raises(TranslationRejected):
        translator.translate(item, "uk")
    assert len(bedrock.calls) == 2
    with pytest.raises(TranslationRejected) as exc:
        translator.translate(item, "uk-UA")
    assert exc.value.status_code == 422
    assert len(bedrock.calls) == 2  # answered from the negative cache


def test_expired_rejection_calls_bedrock_again(item: TextItem, dynamo: FakeDynamo) -> None:
    wall = Clock(WALL)
    answers = iter([tool_input(UK_BAD), tool_input(UK_BAD), tool_input(UK)])
    translator, bedrock = make(dynamo, lambda req: next(answers), wall=wall)
    with pytest.raises(TranslationRejected):
        translator.translate(item, "uk")
    wall.now += REJECTION_TTL_S + 1  # expired, but DynamoDB has not deleted it yet
    result = translator.translate(item, "uk")
    assert result.text == UK and result.cached is False
    assert len(bedrock.calls) == 3
    assert "status" not in dynamo.items["frac_add_1#uk"]  # the good text replaced the marker


def test_rejection_never_overwrites_a_good_translation(item: TextItem, dynamo: FakeDynamo) -> None:
    good = stored_item(UK)

    def put_good_first(req: dict) -> dict:
        dynamo.items["frac_add_1#uk"] = good  # another request succeeded meanwhile
        return tool_input(UK_BAD)

    translator, _ = make(dynamo, put_good_first)
    with pytest.raises(TranslationRejected):
        translator.translate(item, "uk")
    assert dynamo.items["frac_add_1#uk"] is good


# --------------------------------------------------------------------------- source hash


def test_version_or_model_change_makes_stored_items_a_miss(
    item: TextItem, dynamo: FakeDynamo, monkeypatch: pytest.MonkeyPatch
) -> None:
    dynamo.items["frac_add_1#uk"] = stored_item(UK)
    translator, bedrock = make(dynamo, lambda req: tool_input())
    assert translator.translate(item, "uk").cached is True
    monkeypatch.setattr(lt, "TRANSLATION_VERSION", lt.TRANSLATION_VERSION + "-next")
    assert translator.translate(item, "uk").cached is False
    assert len(bedrock.calls) == 1
    assert live_source_hash(EN, {"denominator": "denominator"}, "7/12", "other-model") != HASH


# --------------------------------------------------------------------------- max_tokens


class CutOffClient:
    """First reply is cut off at maxTokens (no tool call), the second one is good."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.good = StubBedrockClient(lambda req: tool_input())

    def converse(self, **request: Any) -> dict:
        self.calls.append(request)
        if len(self.calls) == 1:
            return {
                "output": {"message": {"role": "assistant", "content": [{"text": "Обчисли"}]}},
                "stopReason": "max_tokens",
                "usage": {"inputTokens": 10, "outputTokens": MAX_TOKENS},
            }
        return self.good.converse(**request)


def test_max_tokens_is_retried_with_more_tokens(item: TextItem, dynamo: FakeDynamo) -> None:
    client = CutOffClient()
    translator = CachedBedrockTranslator(
        table=TABLE, model_id=MODEL, region="eu-west-1", bedrock_client=client,
        dynamodb_client=dynamo, clock=Clock(), wall_clock=Clock(WALL),
    )  # fmt: skip
    assert translator.translate(item, "uk").text == UK
    assert [c["inferenceConfig"]["maxTokens"] for c in client.calls] == [
        MAX_TOKENS,
        MAX_TOKENS_RETRY,
    ]


class NoToolUseClient:
    """First reply has no tool call (StructuredOutputError), the second one is good."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.good = StubBedrockClient(lambda req: tool_input())

    def converse(self, **request: Any) -> dict:
        self.calls.append(request)
        if len(self.calls) == 1:
            return {
                "output": {"message": {"role": "assistant", "content": [{"text": "Sure!"}]}},
                "stopReason": "end_turn",
                "usage": {"inputTokens": 10, "outputTokens": 2},
            }
        return self.good.converse(**request)


def test_structured_output_error_is_retried(item: TextItem, dynamo: FakeDynamo) -> None:
    client = NoToolUseClient()
    translator = CachedBedrockTranslator(
        table=TABLE, model_id=MODEL, region="eu-west-1", bedrock_client=client,
        dynamodb_client=dynamo, clock=Clock(),
    )  # fmt: skip
    assert translator.translate(item, "uk").text == UK
    assert len(client.calls) == 2


# --------------------------------------------------------------------------- Bedrock errors


@pytest.mark.parametrize(
    "code", ["ThrottlingException", "TooManyRequestsException", "ServiceQuotaExceededException"]
)
def test_throttling_is_429(item: TextItem, dynamo: FakeDynamo, code: str) -> None:
    translator, bedrock = make(dynamo, lambda req: client_error(code, 429))
    with pytest.raises(TranslationThrottled) as exc:
        translator.translate(item, "uk")
    assert exc.value.status_code == 429
    assert len(bedrock.calls) == 1  # no retries inside the request


@pytest.mark.parametrize(
    "error",
    [
        client_error("ServiceUnavailableException", 503),
        client_error("AccessDeniedException", 403),
        client_error("ValidationException", 400),
        EndpointConnectionError(endpoint_url="https://bedrock.example"),
    ],
)
def test_bedrock_down_is_503(item: TextItem, dynamo: FakeDynamo, error: Exception) -> None:
    translator, _ = make(dynamo, lambda req: error)
    with pytest.raises(TranslationUnavailable) as exc:
        translator.translate(item, "uk")
    assert exc.value.status_code == 503
    assert dynamo.items == {}


# --------------------------------------------------------------------------- logging


def test_one_log_line_without_any_text(
    item: TextItem, dynamo: FakeDynamo, translate_log: list[dict]
) -> None:
    translator, _ = make(dynamo, lambda req: tool_input())
    translator.translate(item, "uk")
    translator.translate(item, "uk")
    assert [(r["item"], r["lang"], r["outcome"], r["cached"]) for r in translate_log] == [
        ("frac_add_1", "uk", "translated", False),
        ("frac_add_1", "uk", "hit", True),
    ]
    first = translate_log[0]
    assert first["attempts"] == 1
    assert first["input_tokens"] == 100 and first["output_tokens"] == 50
    assert "latency_ms" in first
    assert UK not in json.dumps(translate_log, ensure_ascii=False)
    assert "знаменник" not in json.dumps(translate_log, ensure_ascii=False)


def test_rejection_log_has_no_reasons(
    item: TextItem, dynamo: FakeDynamo, translate_log: list[dict]
) -> None:
    translator, _ = make(dynamo, lambda req: tool_input(UK_BAD))
    with pytest.raises(TranslationRejected):
        translator.translate(item, "uk")
    (line,) = translate_log
    assert line["outcome"] == "rejected" and line["attempts"] == 2
    assert line["input_tokens"] == 200
    assert line["problems"] == 1  # a count; the reasons quote the text, so they aren't logged
    assert line["problem_codes"] == ["numbers"]  # fixed category codes only
    assert "differ" not in json.dumps(line)
    assert "Обчисли" not in json.dumps(line, ensure_ascii=False)


# --------------------------------------------------------------------------- real DynamoDB API


def test_dynamodb_params_match_the_real_api(item: TextItem) -> None:
    """botocore validates our get_item/put_item params (and the stubbed replies) against the
    real DynamoDB service model; covers miss -> put -> condition failed -> consistent read."""
    client = boto3.session.Session().client(
        "dynamodb",
        region_name="eu-west-1",
        aws_access_key_id="testing",
        aws_secret_access_key="testing",
    )
    key = {"pk": {"S": "frac_add_1#uk"}}
    with Stubber(client) as stub:
        stub.add_response("get_item", {}, {"TableName": TABLE, "Key": key, "ConsistentRead": False})
        stub.add_client_error(
            "put_item",
            service_error_code="ConditionalCheckFailedException",
            http_status_code=400,
            expected_params={
                "TableName": TABLE,
                "Item": ANY,
                "ConditionExpression": (
                    "attribute_not_exists(pk) OR source_hash <> :h OR attribute_exists(#st)"
                ),
                "ExpressionAttributeNames": {"#st": "status"},
                "ExpressionAttributeValues": {":h": {"S": HASH}},
            },
        )
        stub.add_response(
            "get_item",
            {"Item": stored_item(UK)},
            {"TableName": TABLE, "Key": key, "ConsistentRead": True},
        )
        translator, _ = make(client, lambda req: tool_input())
        result = translator.translate(item, "uk")
        stub.assert_no_pending_responses()
    assert result.cached is True and result.text == UK


def test_put_item_shape_is_valid_for_the_real_api(item: TextItem) -> None:
    client = boto3.session.Session().client(
        "dynamodb",
        region_name="eu-west-1",
        aws_access_key_id="testing",
        aws_secret_access_key="testing",
    )
    with Stubber(client) as stub:
        stub.add_response("get_item", {}, None)
        stub.add_response("put_item", {}, None)
        translator, _ = make(client, lambda req: tool_input())
        assert translator.translate(item, "uk").cached is False
        stub.assert_no_pending_responses()


# --------------------------------------------------------------------------- selection + route


def test_get_translator_needs_table_and_model() -> None:
    _live_translator.cache_clear()
    try:
        for table, model in [("", ""), (TABLE, ""), ("", MODEL)]:
            settings = Settings(_env_file=None, translations_table=table, bedrock_model_id=model)
            assert isinstance(get_translator(settings), UnavailableTranslator)
        settings = Settings(
            _env_file=None, translations_table=TABLE, bedrock_model_id=MODEL, aws_region="eu-west-1"
        )
        live = get_translator(settings)
        assert isinstance(live, CachedBedrockTranslator)
        assert get_translator(settings) is live  # one per process
        assert (live.table, live.model_id, live.region) == (TABLE, MODEL, "eu-west-1")
        assert live._bedrock_client is None and live._dynamodb_client is None  # lazy
    finally:
        _live_translator.cache_clear()


def test_translate_enabled_false_switches_live_translation_off(app_content: dict) -> None:
    from app.content_store import get_content_store
    from app.main import create_app

    _live_translator.cache_clear()
    settings = Settings(
        _env_file=None, translations_table=TABLE, bedrock_model_id=MODEL, translate_enabled=False
    )
    assert isinstance(get_translator(settings), UnavailableTranslator)
    app = create_app(settings)
    store = ContentStore(app_content)
    app.dependency_overrides[get_content_store] = lambda: store
    with TestClient(app) as client:
        assert post(client, "frac_add_1", "uk").status_code == 503
        assert post(client, "frac_add_1", "de").status_code == 200  # prepared: still served
        assert client.get("/health").status_code == 200
    assert Settings(_env_file=None).translate_enabled is True


def test_translate_enabled_reads_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRANSLATE_ENABLED", "false")
    assert Settings(_env_file=None).translate_enabled is False


@pytest.fixture
def live_app(app: FastAPI, dynamo: FakeDynamo) -> tuple[FastAPI, StubBedrockClient]:
    translator, bedrock = make(dynamo, lambda req: tool_input())
    app.dependency_overrides[get_translator] = lambda: translator
    return app, bedrock


def post(client: TestClient, question_id: str, lang: str):
    return client.post("/translate", json={"question_id": question_id, "lang": lang})


def test_route_miss_then_hit(live_app, dynamo: FakeDynamo) -> None:
    app, bedrock = live_app
    with TestClient(app) as client:
        first = post(client, "frac_add_1", "uk")
        assert first.status_code == 200
        assert first.json() == {
            "question_id": "frac_add_1",
            "lang": "uk",
            "text": UK,
            "key_terms": [{"id": "denominator", "text": "знаменник"}],
            "translation_status": "machine",
            "cached": False,
        }
        second = post(client, "frac_add_1", "uk")
        assert second.status_code == 200 and second.json()["cached"] is True
    assert len(bedrock.calls) == 1


def test_route_prepared_language_never_touches_aws(live_app, dynamo: FakeDynamo) -> None:
    app, bedrock = live_app
    with TestClient(app) as client:
        assert post(client, "frac_add_1", "de").json()["cached"] is True
    assert dynamo.calls == [] and bedrock.calls == []


def test_route_errors(live_app, dynamo: FakeDynamo) -> None:
    app, bedrock = live_app
    with TestClient(app) as client:
        assert post(client, "frac_add_1", "xx").status_code == 400
        assert post(client, "nope_1", "uk").status_code == 404
    assert dynamo.calls == [] and bedrock.calls == []


def test_route_maps_throttling_and_rejection(app: FastAPI, dynamo: FakeDynamo) -> None:
    with TestClient(app) as client:
        translator, _ = make(dynamo, lambda req: client_error("ThrottlingException", 429))
        app.dependency_overrides[get_translator] = lambda: translator
        assert post(client, "frac_add_1", "uk").status_code == 429
        translator, _ = make(dynamo, lambda req: tool_input(UK_BAD))
        app.dependency_overrides[get_translator] = lambda: translator
        assert post(client, "frac_add_1", "uk").status_code == 422
        translator, _ = make(
            FakeDynamo(), lambda req: client_error("ServiceUnavailableException", 503)
        )
        app.dependency_overrides[get_translator] = lambda: translator
        assert post(client, "frac_add_1", "uk").status_code == 503


def test_route_echoes_regional_tag(live_app) -> None:
    app, _ = live_app
    pt = "Calcule $\\frac{1}{3} + \\frac{1}{4}$ usando o denominador 12."
    translator, _ = make(FakeDynamo(), lambda req: tool_input(pt, lang="pt-BR", term="denominador"))
    app.dependency_overrides[get_translator] = lambda: translator
    with TestClient(app) as client:
        body = post(client, "frac_add_1", "pt-BR").json()
        prepared = post(client, "frac_add_1", "de-AT").json()
    assert body["lang"] == "pt-BR"
    # prepared languages echo the regional tag too (looked up by the base language)
    assert prepared["lang"] == "de-AT" and prepared["cached"] is True


def test_regional_tag_never_reaches_the_prompt(item: TextItem, dynamo: FakeDynamo) -> None:
    translator, bedrock = make(dynamo, lambda req: tool_input())
    result = translator.translate(item, "uk-UA")
    assert result.lang == "uk-UA"
    prompt = bedrock.calls[0]["messages"][0]["content"][0]["text"]
    assert "Ukrainian (uk)" in prompt
    assert "UA" not in prompt
    assert list(dynamo.items) == ["frac_add_1#uk"]
    assert dynamo.items["frac_add_1#uk"]["lang"] == {"S": "uk"}


def test_crafted_tag_text_never_reaches_bedrock(item: TextItem, dynamo: FakeDynamo) -> None:
    # The route refuses such tags (LANG_PATTERN); the translator must not trust them either.
    translator, bedrock = make(dynamo, lambda req: tool_input())
    translator.translate(item, "uk-pirate")
    assert "pirate" not in json.dumps(bedrock.calls, ensure_ascii=False)
