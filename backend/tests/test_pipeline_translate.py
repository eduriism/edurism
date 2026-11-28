"""pipeline.translate_content: number/LaTeX/key-term checks, job selection, stubbed runs."""

import copy
import json
import re
from collections import Counter
from fractions import Fraction
from pathlib import Path

import pytest

from pipeline import translate_content as tc
from pipeline.bedrock import StubBedrockClient
from pipeline.common import source_hash
from pipeline.translate_content import Job, apply_glossary, check_translation, numbers_in_text

ROOT = Path(__file__).resolve().parents[2]
# Hand-written content as it was before any real pipeline run (content/content.json minus
# generated questions and machine translations), so these tests do not depend on what a run added.
CONTENT_PATH = Path(__file__).parent / "fixtures" / "content_base.json"
CONTENT = json.loads(CONTENT_PATH.read_text(encoding="utf-8"))
FAKE = json.loads(
    (Path(__file__).parent / "fixtures" / "pipeline_fake_bedrock.json").read_text(encoding="utf-8")
)
MODEL = "eu.example.model-v1:0"


def fake_translator(request):
    prompt = request["messages"][0]["content"][0]["text"]
    langs = re.findall(r"\(([a-z]{2})\)", prompt.splitlines()[0].split("into:")[1])
    text = re.search(r"Question:\n(.*?)\n\nKey terms", prompt, re.S)[1]
    canned = FAKE["translations"][text]
    return {
        "translations": [
            {
                "lang": lang,
                "text": canned[lang]["text"],
                "key_terms": [{"id": k, "text": v} for k, v in canned[lang]["key_terms"].items()],
            }
            for lang in langs
        ]
    }


def F(*xs):
    return Counter(Fraction(x) for x in xs)


# ----------------------------------------------------------------------------- numbers


@pytest.mark.parametrize(
    ("text", "lang", "expected"),
    [
        ("A taxi costs 2.5 euros plus 0.5 euros.", "en", F("2.5", "0.5")),
        ("Ein Taxi kostet 2,5 Euro plus 0,5 Euro.", "de", F("2.5", "0.5")),
        ("Bir taksi 2,5 avro.", "tr", F("2.5")),
        ("Un taxi cuesta 2,5 euros.", "es", F("2.5")),
        ("Berechne $\\frac{1}{3} + \\frac{1}{4}$.", "de", F(1, 3, 1, 4)),
        ("Löse $5x = 2.5$.", "de", F(5, "2.5")),  # inside $...$ a dot is decimal in any language
        ("Löse $5x = 2{,}5$.", "de", F(5, "2.5")),  # LaTeX decimal comma
        ("The temperature is −3 degrees.", "en", F(-3)),  # U+2212 minus
        ("Die Temperatur ist -3 Grad.", "de", F(-3)),
        ("Calculate $7 - 3$.", "en", F(7, 3)),  # binary minus is not a sign
        ("Calculate $x^{-2}$ at $x = 2$.", "en", F(-2, 2)),
        ("Calculate ٣ + ٤.", "ar", F()),  # non-ASCII digits are not read as numbers
        ("12 apples, 3 pears", "en", F(12, 3)),
    ],
)
def test_numbers_in_text(text, lang, expected):
    assert numbers_in_text(text, lang) == expected


def test_decimal_comma_vs_dot_across_languages():
    assert numbers_in_text("Divide 0.5 by 2.", "en") == numbers_in_text("Teile 0,5 durch 2.", "de")
    # a dot in German prose is not a decimal point, so the numbers no longer match
    assert numbers_in_text("Teile 0.5 durch 2.", "de") != numbers_in_text("Divide 0.5 by 2.", "en")
    # a comma in English prose is not a decimal comma
    assert numbers_in_text("Divide 0,5 by 2.", "en") != numbers_in_text("Teile 0,5 durch 2.", "de")


# ----------------------------------------------------------------------------- check_translation

SOURCE = "What is the slope of the line $f(x) = 2.5x + 1$ after 3 steps of 0.5?"
JOB = Job("func_linear_g1", "generated", SOURCE, {"slope": "slope"}, "2.5", ["de"])
DE_OK = "Wie groß ist die Steigung der Geraden $f(x) = 2.5x + 1$ nach 3 Schritten von 0,5?"


def check(text, terms=None, lang="de", glossary=None):
    terms = {"slope": "Steigung"} if terms is None else terms
    raw_terms = [{"id": k, "text": v} for k, v in terms.items()]
    tr = apply_glossary({"lang": lang, "text": text, "key_terms": raw_terms}, glossary or {})
    return check_translation(JOB, lang, tr, raw_terms)


def test_good_translation_passes():
    assert check(DE_OK) == []


@pytest.mark.parametrize(
    ("text", "fragment"),
    [
        (DE_OK.replace("nach 3", "nach 4"), "numbers"),
        (DE_OK.replace("0,5", "0.5"), "numbers"),  # wrong decimal separator for German prose
        (DE_OK.replace("0,5", "0,5 (also 1/2)"), "numbers"),  # leaks an extra number
        (DE_OK.replace("2.5x", "2{,}5x"), "LaTeX differs"),
        (DE_OK.replace("$f(x) = 2.5x + 1$", "f(x) = 2.5x + 1"), "LaTeX differs"),
        (DE_OK.replace("+ 1$", "+ 1"), "unbalanced"),
        (DE_OK.replace("Steigung", "Neigung"), "does not occur in the text"),
        (SOURCE, "not translated"),
    ],
)
def test_bad_translations_are_rejected(text, fragment):
    assert any(fragment in p for p in check(text)), check(text)


def test_key_term_ids_must_match_the_source():
    assert any("key term ids" in p for p in check(DE_OK, terms={}))
    assert any(
        "key term ids" in p for p in check(DE_OK, terms={"slope": "Steigung", "line": "Gerade"})
    )


def test_glossary_word_wins_over_the_model_word():
    # the model says "Anstieg", but the app already uses "Steigung" for slope in German
    tr = apply_glossary(
        {"lang": "de", "text": DE_OK, "key_terms": [{"id": "slope", "text": "Anstieg"}]},
        {"slope": "Steigung"},
    )
    assert tr["key_terms"] == {"slope": "Steigung"}


# ----------------------------------------------------------------------------- jobs


def generated_q(qid="frac_div_g1", text="Calculate $\\frac{3}{4} : \\frac{1}{2}$."):
    return {
        "id": qid,
        "concept": "frac_div",
        "answer": "3/2",
        "answer_type": "fraction",
        "text": {"en": text},
        "translation_status": {"en": "machine"},
    }


def test_jobs_never_overwrite_handwritten_or_reviewed_text():
    content = copy.deepcopy(CONTENT)
    g = generated_q()
    reviewed = dict(
        generated_q(),
        text={"en": g["text"]["en"], "de": "Berechne ..."},
        translation_status={"en": "machine", "de": "reviewed"},
    )
    content["questions"].append(reviewed)

    jobs = tc.collect_jobs(content, [g], ["de", "tr", "es"], {}, handwritten=True)
    by_id = {j.item_id: j for j in jobs}

    assert by_id["frac_div_g1"].langs == ["tr", "es"]  # de is reviewed in content
    q = next(q for q in CONTENT["questions"] if q["id"] == "int_mul_1")  # has de, en, tr, es
    assert "int_mul_1" not in by_id
    q = next(q for q in CONTENT["questions"] if q["id"] == "powers_1")  # has de, en only
    assert by_id["powers_1"].langs == ["tr", "es"]
    assert set(q["text"]) == {"de", "en"}


def test_jobs_skip_up_to_date_translations_unless_forced():
    g = generated_q()
    job = tc._job_for(g, "generated")
    existing = {"de": {"frac_div_g1": {"source_hash": job.hash}}, "tr": {}}
    (j,) = tc.collect_jobs(CONTENT, [g], ["de", "tr"], existing)
    assert j.langs == ["tr"]
    (j,) = tc.collect_jobs(CONTENT, [g], ["de", "tr"], existing, force=True)
    assert j.langs == ["de", "tr"]
    stale = {"de": {"frac_div_g1": {"source_hash": source_hash("old", {}, "3/2")}}}
    (j,) = tc.collect_jobs(CONTENT, [g], ["de"], stale)
    assert j.langs == ["de"]


def test_failed_language_is_retried_once_alone():
    job = Job(
        "frac_div_g1",
        "generated",
        "Calculate $\\frac{3}{4} : \\frac{1}{2}$.",
        {},
        "3/2",
        ["de", "tr"],
    )
    replies = [
        {
            "translations": [
                {"lang": "de", "text": "Berechne $\\frac{3}{4} : \\frac{1}{2}$.", "key_terms": []},
                {
                    "lang": "tr",
                    "text": "$\\frac{3}{4} : \\frac{1}{3}$ işlemini hesapla.",
                    "key_terms": [],
                },
            ]
        },
        {
            "translations": [
                {
                    "lang": "tr",
                    "text": "$\\frac{3}{4} : \\frac{1}{2}$ işlemini hesapla.",
                    "key_terms": [],
                },
            ]
        },
    ]
    client = StubBedrockClient(lambda req: replies.pop(0))
    state = tc.RunState(glossary={}, translations={}, client=client, model_id=MODEL)

    done = tc.translate_job(state, job)

    assert set(done) == {"de", "tr"}
    assert len(client.calls) == 2
    retry = client.calls[1]["messages"][0]["content"][0]["text"]
    assert "into: Turkish (tr)." in retry and "German" not in retry.splitlines()[0]
    assert "LaTeX differs" in retry
    assert done["tr"]["answer"] == "3/2" and done["tr"]["source_hash"] == job.hash


def test_cli_end_to_end_with_stub(tmp_path, monkeypatch):
    monkeypatch.setenv("BEDROCK_MODEL_ID", MODEL)
    out_dir = tmp_path / "out"
    questions = []
    for i, (concept, items) in enumerate(FAKE["questions"].items()):
        for n, item in enumerate(items, start=1):
            q = generated_q(f"{concept}_g{n}", item["text"])
            q.update(concept=concept, answer=item["answer"], answer_type=item["answer_type"])
            if item["key_terms"]:
                q["key_terms"] = [
                    {"id": t["id"], "text": {"en": t["text"]}} for t in item["key_terms"]
                ]
            questions.append(q)
        assert i < 3
    out_dir.mkdir()
    (out_dir / "questions_en.json").write_text(
        json.dumps({"questions": questions}), encoding="utf-8"
    )
    client = StubBedrockClient(fake_translator)

    rc = tc.main(["--content", str(CONTENT_PATH), "--out-dir", str(out_dir)], client=client)

    assert rc == 0
    assert len(client.calls) == 9  # one call per question, all three languages at once
    for lang in ("de", "tr", "es"):
        items = json.loads((out_dir / "translations" / f"{lang}.json").read_text("utf-8"))["items"]
        assert len(items) == 9
    de = json.loads((out_dir / "translations" / "de.json").read_text("utf-8"))["items"]
    assert de["func_linear_g1"]["key_terms"] == {"slope": "Steigung"}
    # nothing left to do on a second run
    assert tc.main(["--content", str(CONTENT_PATH), "--out-dir", str(out_dir)], client=client) == 0
    assert len(client.calls) == 9


def test_cli_dry_run_makes_no_calls(tmp_path, capsys):
    # Drop powers_1's Turkish text so there is work to plan, whatever the real content holds.
    data = json.loads(CONTENT_PATH.read_text(encoding="utf-8"))
    q = next(q for q in data["questions"] if q["id"] == "powers_1")
    q["text"].pop("tr", None)
    q["translation_status"].pop("tr", None)
    content = tmp_path / "content.json"
    content.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    out_dir = tmp_path / "out"
    out_dir.mkdir()

    client = StubBedrockClient(fake_translator)
    rc = tc.main(
        ["--dry-run", "--handwritten", "--content", str(content), "--out-dir", str(out_dir)],
        client=client,
    )
    assert rc == 0 and client.calls == []
    assert "powers_1" in capsys.readouterr().out
    assert list(out_dir.iterdir()) == []
