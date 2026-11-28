from __future__ import annotations

import json
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response

from app.config import BACKEND_DIR, Settings
from app.content_store import KeyTerm, TextItem
from app.main import create_app
from app.translator import (
    TranslatedTerm,
    Translation,
    TranslationError,
    TranslationRejected,
    TranslationThrottled,
    get_translator,
    prepared_translation,
)

REAL_CONTENT = BACKEND_DIR.parent / "content" / "content.json"


class FakeTranslator:
    def __init__(self) -> None:
        self.error: TranslationError | None = None
        self.calls: list[tuple[str, str]] = []

    def translate(self, item: TextItem, lang: str) -> Translation:
        self.calls.append((item.id, lang))
        if self.error:
            raise self.error
        return Translation(
            lang=lang,
            text=f"[{lang}] {item.text['en']}",
            key_terms=tuple(TranslatedTerm(t.id, f"[{lang}] {t.id}") for t in item.key_terms),
            translation_status="machine",
            cached=False,
        )


@pytest.fixture
def fake(app: FastAPI) -> FakeTranslator:
    translator = FakeTranslator()
    app.dependency_overrides[get_translator] = lambda: translator
    return translator


def post(client: TestClient, question_id: str, lang: str) -> Response:
    return client.post("/translate", json={"question_id": question_id, "lang": lang})


# --------------------------------------------------------------------------- prepared languages


def test_prepared_question(client: TestClient, fake: FakeTranslator) -> None:
    resp = post(client, "frac_add_1", "de")
    assert resp.status_code == 200
    assert resp.json() == {
        "question_id": "frac_add_1",
        "lang": "de",
        "text": "Berechne $\\frac{1}{3} + \\frac{1}{4}$ und gib den Nenner 12 an.",
        "key_terms": [{"id": "denominator", "text": "Nenner"}],
        "translation_status": "human",
        "cached": True,
    }
    assert fake.calls == []  # prepared languages never reach the translator


def test_prepared_status_comes_from_content(client: TestClient) -> None:
    assert post(client, "frac_add_1", "en").json()["translation_status"] == "reviewed"
    body = post(client, "frac_add_1", "tr").json()
    assert body["translation_status"] == "machine"
    assert body["key_terms"] == [{"id": "denominator", "text": "payda"}]


def test_prepared_entry(client: TestClient) -> None:
    resp = post(client, "entry_garden", "en")
    assert resp.status_code == 200
    body = resp.json()
    assert body["question_id"] == "entry_garden"
    assert body["key_terms"] == [{"id": "fraction", "text": "fraction"}]
    assert body["translation_status"] == "machine"


def test_question_without_key_terms(client: TestClient) -> None:
    assert post(client, "frac_equiv_1", "en").json()["key_terms"] == []


def test_regional_tag_falls_back_to_base_language(client: TestClient) -> None:
    body = post(client, "frac_add_1", "de-AT").json()
    assert body["lang"] == "de-AT"  # echoed; served from the prepared base language
    assert body["text"] == post(client, "frac_add_1", "de").json()["text"]
    assert body["key_terms"] == [{"id": "denominator", "text": "Nenner"}]


def test_prepared_translation_drops_terms_missing_the_language() -> None:
    item = TextItem(
        id="q",
        kind="question",
        concept="c",
        text={"de": "Text", "en": "Text"},
        key_terms=(KeyTerm("a", {"de": "A", "en": "A"}), KeyTerm("b", {"en": "B"})),
        translation_status={},
    )
    result = prepared_translation(item, "de")
    assert result is not None
    assert result.key_terms == (TranslatedTerm(id="a", text="A"),)
    assert result.translation_status == "machine"  # no recorded review = machine
    assert prepared_translation(item, "uk") is None


# --------------------------------------------------------------------------- errors


def test_unknown_id_is_404(client: TestClient) -> None:
    assert post(client, "nope_1", "de").status_code == 404


@pytest.mark.parametrize(
    "lang",
    [
        "", "DE", "german", "d", "de_DE", "de-", "de-A", "1e", "de x", "de-at", "uk-x1",
        "uk-pirate", "de-Latn-AT-x", "uk-" + "a" * 30, "en-" + "-".join(["abcdefgh"] * 3),
    ],
)  # fmt: skip
def test_bad_lang_is_400(client: TestClient, lang: str) -> None:
    assert post(client, "frac_add_1", lang).status_code == 400


@pytest.mark.parametrize("lang", ["de", "de-AT", "sr-Latn", "zh-Hant-TW", "es-419", "ckb"])
def test_well_formed_lang_tags_are_accepted(client: TestClient, lang: str) -> None:
    assert post(client, "frac_add_1", lang).status_code != 400


@pytest.mark.parametrize(
    "body",
    [
        {"lang": "de"},
        {"question_id": "frac_add_1"},
        {"question_id": "frac_add_1", "lang": "de", "extra": 1},
        {"question_id": 5, "lang": "de"},
        [],
    ],
)
def test_malformed_request_is_400(client: TestClient, body: object) -> None:
    assert client.post("/translate", json=body).status_code == 400


def test_invalid_json_is_400(client: TestClient) -> None:
    resp = client.post(
        "/translate", content=b"{not json", headers={"content-type": "application/json"}
    )
    assert resp.status_code == 400


def test_unprepared_language_is_503_by_default(client: TestClient) -> None:
    resp = post(client, "frac_add_1", "uk")
    assert resp.status_code == 503
    assert resp.json() == {"detail": "On-demand translation is not available yet."}


# --------------------------------------------------------------------------- translator seam


def test_unprepared_language_uses_translator(client: TestClient, fake: FakeTranslator) -> None:
    resp = post(client, "frac_add_1", "uk")
    assert resp.status_code == 200
    assert resp.json() == {
        "question_id": "frac_add_1",
        "lang": "uk",
        "text": "[uk] Calculate $\\frac{1}{3} + \\frac{1}{4}$ using the denominator 12.",
        "key_terms": [{"id": "denominator", "text": "[uk] denominator"}],
        "translation_status": "machine",
        "cached": False,
    }
    assert fake.calls == [("frac_add_1", "uk")]


@pytest.mark.parametrize(
    ("error", "status"),
    [(TranslationRejected("bad output"), 422), (TranslationThrottled("slow down"), 429)],
)
def test_translator_errors_map_to_status(
    client: TestClient, fake: FakeTranslator, error: TranslationError, status: int
) -> None:
    fake.error = error
    assert post(client, "frac_add_1", "uk").status_code == status


def test_log_line_carries_cached_flag(client: TestClient, request_log: list[dict]) -> None:
    post(client, "frac_add_1", "de")
    assert [(r["route"], r["status"], r.get("cached")) for r in request_log] == [
        ("/translate", 200, True)
    ]


def test_log_line_never_contains_the_request_body(
    client: TestClient, request_log: list[dict]
) -> None:
    post(client, "frac_add_1", "uk")
    assert len(request_log) == 1
    assert "frac_add_1" not in str(request_log)
    assert "uk" not in str(request_log)


# --------------------------------------------------------------------------- real content


@pytest.fixture
def real_client() -> Iterator[TestClient]:
    if not REAL_CONTENT.is_file():
        pytest.skip("content/content.json not present")
    settings = Settings(_env_file=None, content_path=str(REAL_CONTENT), git_sha="test-sha")
    with TestClient(create_app(settings)) as c:
        yield c


def _real_entry() -> dict:
    content = json.loads(REAL_CONTENT.read_text(encoding="utf-8"))
    return next(e for e in content["entries"] if e.get("key_terms") and "tr" in e["text"])


def test_real_content_entry_in_turkish(real_client: TestClient) -> None:
    entry = _real_entry()
    resp = post(real_client, entry["id"], "tr")
    assert resp.status_code == 200
    body = resp.json()
    assert body["lang"] == "tr"
    assert body["cached"] is True
    assert body["text"] == entry["text"]["tr"]
    assert {t["id"] for t in body["key_terms"]} == {t["id"] for t in entry["key_terms"]}
    assert all(t["text"] for t in body["key_terms"])


def test_real_content_unprepared_language(real_client: TestClient) -> None:
    assert post(real_client, _real_entry()["id"], "uk").status_code == 503
