"""pipeline.build_content: merge rules, idempotency, refusing invalid output, full stubbed run."""

import copy
import json
import re
from pathlib import Path

from pipeline import build_content as bc
from pipeline import generate_questions as gen
from pipeline import translate_content as tc
from pipeline.bedrock import StubBedrockClient
from pipeline.common import dumps_stable, source_hash

ROOT = Path(__file__).resolve().parents[2]
# Hand-written content as it was before any real pipeline run (content/content.json minus
# generated questions and machine translations), so these tests do not depend on what a run added.
CONTENT_PATH = Path(__file__).parent / "fixtures" / "content_base.json"
SCHEMA_PATH = ROOT / "content" / "schema.json"
CONTENT = json.loads(CONTENT_PATH.read_text(encoding="utf-8"))
FAKE = json.loads(
    (Path(__file__).parent / "fixtures" / "pipeline_fake_bedrock.json").read_text(encoding="utf-8")
)
MODEL = "eu.example.model-v1:0"


def no_errors(content):
    return []


def gen_q(qid, text="Calculate $\\frac{3}{4} : \\frac{1}{2}$.", answer="3/2", concept=None):
    return {
        "id": qid,
        "concept": concept or qid.rsplit("_g", 1)[0],
        "answer": answer,
        "answer_type": "fraction",
        "text": {"en": text},
        "mistakes": [{"answer": "3/8", "misconception": "multiplied_instead_of_divided"}],
        "translation_status": {"en": "machine"},
        "solution_expr": "(3/4)/(1/2)",
        "model_id": MODEL,
    }


def record(q, text, lang_terms=None):
    terms = {t["id"]: t["text"]["en"] for t in q.get("key_terms", [])}
    return {
        "source_lang": "en",
        "source_hash": source_hash(q["text"]["en"], terms, q["answer"]),
        "answer": q["answer"],
        "text": text,
        "key_terms": lang_terms or {},
        "model_id": MODEL,
    }


def de_record(q):
    return record(q, "Berechne " + q["text"]["en"].removeprefix("Calculate "))


def handwritten_ids(content):
    return [q["id"] for q in content["questions"] if not re.search(r"_g[0-9]+$", q["id"])]


# ----------------------------------------------------------------------------- merge rules


def test_no_pipeline_output_reproduces_the_base_exactly():
    content, report = bc.merge_content(CONTENT, [], {})
    assert content == CONTENT
    assert dumps_stable(content) == CONTENT_PATH.read_text(encoding="utf-8")
    assert report.generated == [] and report.handwritten == len(CONTENT["questions"])


def test_handwritten_questions_are_kept_and_generated_appended_in_order():
    g = [
        gen_q("lin_eq_g1", "Calculate $\\frac{1}{2} : 2$.", "1/4"),
        gen_q("frac_div_g2"),
        gen_q("frac_div_g1", "Calculate $\\frac{1}{3} : 2$.", "1/6"),
    ]
    tr = {"de": {q["id"]: de_record(q) for q in g}}
    content, report = bc.merge_content(CONTENT, g, tr)

    n = len(CONTENT["questions"])
    assert content["questions"][:n] == CONTENT["questions"]  # untouched, same order
    # generated: concept order of the map (frac_div before lin_eq), then N
    assert [q["id"] for q in content["questions"][n:]] == [
        "frac_div_g1",
        "frac_div_g2",
        "lin_eq_g1",
    ]
    q = content["questions"][n]
    assert list(q) == [
        "id",
        "concept",
        "answer",
        "answer_type",
        "text",
        "mistakes",
        "translation_status",
    ]  # no solution_expr / model_id
    assert list(q["text"]) == ["de", "en"]
    assert q["translation_status"] == {"de": "machine", "en": "machine"}
    for key in ("concepts", "entries", "repairs", "version"):
        assert content[key] == CONTENT[key]


def test_generated_questions_are_replaced_on_rebuild():
    first, _ = bc.merge_content(
        CONTENT, [gen_q("frac_div_g1")], {"de": {"frac_div_g1": de_record(gen_q("frac_div_g1"))}}
    )
    new = gen_q("frac_div_g1", "Calculate $\\frac{5}{6} : \\frac{1}{3}$.", "5/2")
    second, report = bc.merge_content(first, [new], {"de": {"frac_div_g1": de_record(new)}})

    (q,) = [q for q in second["questions"] if q["id"] == "frac_div_g1"]
    assert q["answer"] == "5/2" and "5}{6}" in q["text"]["de"]
    assert handwritten_ids(second) == handwritten_ids(CONTENT)
    assert len(second["questions"]) == len(CONTENT["questions"]) + 1


def test_generated_questions_gone_from_out_are_removed_unless_reviewed():
    g1, g2 = gen_q("frac_div_g1"), gen_q("frac_div_g2", "Calculate $\\frac{1}{3} : 2$.", "1/6")
    built, _ = bc.merge_content(
        CONTENT, [g1, g2], {"de": {q["id"]: de_record(q) for q in (g1, g2)}}
    )
    next(q for q in built["questions"] if q["id"] == "frac_div_g2")["translation_status"]["de"] = (
        "reviewed"
    )
    rebuilt, report = bc.merge_content(built, [], {})
    assert report.orphans_dropped == ["frac_div_g1"]
    assert report.orphans_kept == ["frac_div_g2"]
    assert [q["id"] for q in rebuilt["questions"] if q["id"].startswith("frac_div_g")] == [
        "frac_div_g2"
    ]


def test_reviewed_text_of_a_generated_question_is_never_overwritten():
    g = gen_q("frac_div_g1")
    built, _ = bc.merge_content(CONTENT, [g], {"de": {g["id"]: de_record(g)}})
    q = next(q for q in built["questions"] if q["id"] == "frac_div_g1")
    q["text"]["de"] = "Rechne $\\frac{3}{4} : \\frac{1}{2}$ aus."
    q["translation_status"]["de"] = "human"

    rebuilt, _ = bc.merge_content(built, [g], {"de": {g["id"]: de_record(g)}})
    q2 = next(q for q in rebuilt["questions"] if q["id"] == "frac_div_g1")
    assert q2["text"]["de"] == "Rechne $\\frac{3}{4} : \\frac{1}{2}$ aus."
    assert q2["translation_status"]["de"] == "human"


def test_handwritten_questions_only_gain_missing_languages():
    powers = next(q for q in CONTENT["questions"] if q["id"] == "powers_1")
    int_mul = next(q for q in CONTENT["questions"] if q["id"] == "int_mul_1")  # already has tr
    tr = {
        "tr": {
            "powers_1": record(powers, powers["text"]["en"].replace("Calculate", "Hesapla")),
            "int_mul_1": record(int_mul, "OVERWRITE ATTEMPT $7 \\cdot 8$"),
        }
    }
    content, report = bc.merge_content(CONTENT, [], tr)

    p = next(q for q in content["questions"] if q["id"] == "powers_1")
    assert list(p["text"])[:2] == list(powers["text"]) and "tr" in p["text"]
    assert p["translation_status"]["tr"] == "machine"
    assert next(q for q in content["questions"] if q["id"] == "int_mul_1") == int_mul
    assert report.langs_added == ["powers_1:tr"]


def test_stale_translations_and_changed_answers_are_skipped():
    g = gen_q("frac_div_g1")
    stale = de_record(g) | {"source_hash": "0000000000000000"}
    _, report = bc.merge_content(CONTENT, [g], {"de": {g["id"]: stale}}, require_langs=["en"])
    assert report.stale == ["frac_div_g1:de"]
    wrong_answer = de_record(g) | {"answer": "2/3"}
    _, report = bc.merge_content(
        CONTENT, [g], {"de": {g["id"]: wrong_answer}}, require_langs=["en"]
    )
    assert report.stale == ["frac_div_g1:de"]


def test_generated_questions_without_required_languages_are_left_out():
    content, report = bc.merge_content(CONTENT, [gen_q("frac_div_g1")], {})
    assert report.skipped == ["frac_div_g1: no text in ['de']"]
    assert content == CONTENT
    content, _ = bc.merge_content(CONTENT, [gen_q("frac_div_g1")], {}, require_langs=["en"])
    assert content["questions"][-1]["id"] == "frac_div_g1"


def test_non_generated_ids_and_unknown_concepts_in_out_are_ignored():
    bad = [gen_q("frac_div_1", concept="frac_div"), gen_q("nope_g1")]
    content, report = bc.merge_content(CONTENT, bad, {}, require_langs=["en"])
    assert content == CONTENT
    assert len(report.skipped) == 2


# ----------------------------------------------------------------------------- CLI: write, refuse


def write_out(out_dir, generated, translations):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "questions_en.json").write_text(dumps_stable({"questions": generated}), "utf-8")
    for lang, items in translations.items():
        (out_dir / "translations").mkdir(exist_ok=True)
        (out_dir / "translations" / f"{lang}.json").write_text(
            dumps_stable({"lang": lang, "items": items}), "utf-8"
        )


def test_build_is_idempotent(tmp_path):
    g = gen_q("frac_div_g1")
    write_out(tmp_path / "out", [g], {"de": {g["id"]: de_record(g)}})
    target = tmp_path / "content.json"
    args = [
        "--content",
        str(CONTENT_PATH),
        "--out",
        str(target),
        "--out-dir",
        str(tmp_path / "out"),
    ]
    assert bc.main(args, validator=no_errors) == 0
    first = target.read_bytes()
    # rebuilding from the built file (as the next run does) gives the same bytes
    again = ["--content", str(target), "--out-dir", str(tmp_path / "out")]
    assert bc.main(again, validator=no_errors) == 0
    assert target.read_bytes() == first
    assert first.endswith(b"\n") and b"Berechne" in first  # ensure_ascii=False, newline


def test_build_refuses_to_write_invalid_content(tmp_path, capsys):
    g = gen_q("frac_div_g1")
    write_out(tmp_path / "out", [g], {"de": {g["id"]: de_record(g)}})
    target = tmp_path / "content.json"
    target.write_text("ORIGINAL", encoding="utf-8")

    def failing(content):
        return ["[question frac_div_g1] something is wrong"]

    args = [
        "--content",
        str(CONTENT_PATH),
        "--out",
        str(target),
        "--out-dir",
        str(tmp_path / "out"),
    ]
    assert bc.main(args, validator=failing) == 1
    assert target.read_text(encoding="utf-8") == "ORIGINAL"
    assert "REFUSED" in capsys.readouterr().err


def test_dry_run_writes_nothing(tmp_path):
    target = tmp_path / "content.json"
    args = [
        "--dry-run",
        "--content",
        str(CONTENT_PATH),
        "--out",
        str(target),
        "--out-dir",
        str(tmp_path / "out"),
    ]
    assert bc.main(args, validator=no_errors) == 0
    assert not target.exists()


def test_crlf_checkout_is_seen_as_unchanged(tmp_path, capsys):
    base = tmp_path / "content.json"
    base.write_bytes(CONTENT_PATH.read_text(encoding="utf-8").replace("\n", "\r\n").encode())
    before = base.read_bytes()
    assert (
        bc.main(["--content", str(base), "--out-dir", str(tmp_path / "out")], validator=no_errors)
        == 0
    )
    assert base.read_bytes() == before
    assert "unchanged" in capsys.readouterr().out


# ----------------------------------------------------------------------------- full stubbed run


def fake_model(request):
    prompt = request["messages"][0]["content"][0]["text"]
    if request["toolConfig"]["toolChoice"]["tool"]["name"] == "submit_questions":
        concept = re.search(r"\(id: ([a-z_]+)\)", prompt)[1]
        count = int(re.search(r"Write (\d+) new", prompt)[1])
        fresh = [q for q in FAKE["questions"][concept] if q["text"] not in prompt]
        return {"questions": copy.deepcopy(fresh[:count])}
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


def test_generate_translate_build_with_the_real_validator(tmp_path, monkeypatch):
    """generate -> translate -> build on the real content, Bedrock stubbed, A1's validator."""
    monkeypatch.setenv("BEDROCK_MODEL_ID", MODEL)
    out_dir, target = tmp_path / "out", tmp_path / "content.json"
    client = StubBedrockClient(fake_model)
    common = ["--content", str(CONTENT_PATH), "--out-dir", str(out_dir)]

    assert gen.main(common, client=client) == 0
    assert tc.main(common, client=client) == 0
    assert bc.main([*common, "--out", str(target), "--schema", str(SCHEMA_PATH)]) == 0

    built = json.loads(target.read_text(encoding="utf-8"))
    generated = [q for q in built["questions"] if re.search(r"_g[0-9]+$", q["id"])]
    assert len(generated) == 9
    assert all(set(q["text"]) == {"de", "en", "tr", "es"} for q in generated)
    assert all("solution_expr" not in q for q in generated)
    assert handwritten_ids(built) == handwritten_ids(CONTENT)
    taxi = next(q for q in generated if "taxi" in q["text"]["en"])
    assert "2,5" in taxi["text"]["de"] and taxi["answer"] == "5.5"

    from pipeline.validate import validate_content

    assert validate_content(built, json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))) == []
    # and a rebuild from the built file is byte-identical
    before = target.read_bytes()
    assert bc.main(["--content", str(target), "--out-dir", str(out_dir)]) == 0
    assert target.read_bytes() == before
