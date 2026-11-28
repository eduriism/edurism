import copy
import json
import re
from pathlib import Path

import pytest

from pipeline.validate import is_v2, license_problem, main, validate

ROOT = Path(__file__).resolve().parents[2]
CONTENT_PATH = ROOT / "content" / "content.json"
SCHEMA = json.loads((ROOT / "content" / "schema.json").read_text(encoding="utf-8"))
CONTENT = json.loads(CONTENT_PATH.read_text(encoding="utf-8"))
# The broken-copy tests mutate a fixed v1 file, so they don't depend on the shipped content.
V1_PATH = Path(__file__).parent / "fixtures" / "content_base.json"
V1 = json.loads(V1_PATH.read_text(encoding="utf-8"))


def errors_for(data) -> list[str]:
    return validate(data, SCHEMA).errors


def broken(mutate, base=V1):
    data = copy.deepcopy(base)
    mutate(data)
    return errors_for(data)


def question(data, qid):
    return next(q for q in data["questions"] if q["id"] == qid)


def concept(data, cid):
    return next(c for c in data["concepts"] if c["id"] == cid)


def assert_one_error_containing(errors, *fragments):
    hits = [e for e in errors if all(f in e for f in fragments)]
    assert hits, f"expected an error containing {fragments}, got: {errors}"


# ------------------------------------------------------------------ the real content


def test_real_content_is_valid():
    assert errors_for(CONTENT) == []


def test_cli_passes_on_real_content(capsys):
    assert main([str(CONTENT_PATH)]) == 0
    assert "OK:" in capsys.readouterr().out


def test_v1_fixture_is_valid():
    assert errors_for(V1) == []


def test_nothing_is_marked_reviewed():
    """Nobody has reviewed a translation yet: every translation stays 'machine'. In v2 the
    English text is the cited source itself (status human); v1 text was AI-written (machine)."""
    for item in CONTENT["questions"] + CONTENT["entries"]:
        for lang, status in item.get("translation_status", {}).items():
            allowed = {"machine", "human"} if is_v2(CONTENT) and lang == "en" else {"machine"}
            assert status in allowed, (item["id"], lang, status)


v2_only = pytest.mark.skipif(not is_v2(CONTENT), reason="content/content.json is not v2 yet")


def _ccss_id(code: str) -> str:
    return "ccss_" + re.sub(r"[^a-z0-9]+", "_", code.lower()).strip("_")


@v2_only
def test_v2_concepts_come_from_the_standards_graph():
    for c in CONTENT["concepts"]:
        assert c["id"] == _ccss_id(c["source"]["code"]), c["id"]
        assert c["source"].get("statement"), c["id"]


@v2_only
def test_v2_covered_topics_have_entries_with_answers():
    entries = {e["id"]: e for e in CONTENT["entries"]}
    assert {"entry_cond_prob", "entry_linear_eq", "entry_area_rect"} <= set(entries)
    for e in entries.values():
        assert e.get("answer") and e["class_language"] in e["text"], e["id"]


@v2_only
def test_v2_has_no_ai_written_repairs_or_generated_questions():
    assert CONTENT["repairs"] == []
    assert not [q["id"] for q in CONTENT["questions"] if re.search(r"_g[0-9]+$", q["id"])]


# ------------------------------------------------------------------ broken copies


def test_schema_violation_names_the_question():
    errs = broken(lambda d: question(d, "frac_add_1").update(answer_type="ratio"))
    assert_one_error_containing(errs, "schema question frac_add_1", "answer_type")


def test_schema_rejects_bad_language_code():
    errs = broken(lambda d: question(d, "frac_add_1")["text"].update({"German": "x"}))
    assert_one_error_containing(errs, "schema question frac_add_1")


def test_schema_rejects_unknown_field():
    errs = broken(lambda d: question(d, "frac_add_1").update(solution="7/12"))
    assert_one_error_containing(errs, "schema question frac_add_1", "solution")


def test_schema_requires_two_exercises_per_step():
    errs = broken(lambda d: d["repairs"][0]["steps"][0]["exercises"].pop())
    assert_one_error_containing(errs, "schema repair frac_add")


def test_entry_answer_needs_answer_type():
    errs = broken(lambda d: d["entries"][0].pop("answer_type"))
    assert_one_error_containing(errs, "schema entry entry_derivative")


def test_unknown_prereq():
    errs = broken(lambda d: concept(d, "frac_add")["prereqs"].append("frac_magic"))
    assert_one_error_containing(errs, "concept frac_add", "unknown prereq 'frac_magic'")


def test_prereq_cycle():
    def mutate(d):
        concept(d, "frac_concept")["prereqs"].append("frac_add")
        concept(d, "frac_concept")["layer"] = 9  # keep layers out of the way

    errs = broken(mutate)
    assert_one_error_containing(errs, "prerequisite cycle", "frac_add", "frac_concept")


def test_layer_must_be_above_prereqs():
    errs = broken(lambda d: concept(d, "alg_frac").update(layer=2))
    assert_one_error_containing(errs, "concept alg_frac", "layer 2", "frac_add")


def test_question_with_unknown_concept():
    errs = broken(lambda d: question(d, "frac_add_1").update(concept="nope"))
    assert_one_error_containing(errs, "question frac_add_1", "unknown concept 'nope'")


def test_duplicate_id():
    errs = broken(lambda d: question(d, "frac_add_2").update(id="frac_add_1"))
    assert_one_error_containing(errs, "frac_add_1", "used 2 times")


def test_unparsable_answer():
    errs = broken(lambda d: question(d, "frac_add_1").update(answer="seven twelfths"))
    assert_one_error_containing(errs, "question frac_add_1", "can't be parsed")


def test_answer_type_mismatch():
    errs = broken(lambda d: question(d, "int_mul_1").update(answer_type="fraction"))
    assert_one_error_containing(errs, "question int_mul_1", "not written as a fraction")


def test_fraction_not_in_lowest_terms():
    errs = broken(lambda d: question(d, "frac_add_1").update(answer="14/24"))
    assert_one_error_containing(errs, "question frac_add_1", "lowest terms", "7/12")


def test_mistake_equal_to_answer():
    errs = broken(
        lambda d: question(d, "frac_add_1")["mistakes"].append(
            {"answer": "14/24", "misconception": "oops"}
        )
    )
    assert_one_error_containing(errs, "question frac_add_1", "equals the correct answer")


def test_entry_attempt_equal_to_answer():
    errs = broken(lambda d: d["entries"][0].update(attempt="13/36"))
    assert_one_error_containing(errs, "entry entry_derivative", "attempt")


def test_number_mismatch_across_languages():
    def mutate(d):
        q = question(d, "area_rect_word_1")
        q["text"]["tr"] = q["text"]["tr"].replace("5 m", "6 m")

    errs = broken(mutate)
    assert_one_error_containing(errs, "question area_rect_word_1", "text.tr", "numbers")


def test_math_mismatch_across_languages():
    def mutate(d):
        q = question(d, "frac_add_1")
        q["text"]["en"] = "Calculate $\\frac{1}{3} + \\frac{1}{5}$."

    errs = broken(mutate)
    assert_one_error_containing(errs, "question frac_add_1", "text.en", "math differs")


def test_unbalanced_dollar():
    errs = broken(lambda d: question(d, "frac_add_1")["text"].update(en="Calculate $1/3 + 1/4."))
    assert_one_error_containing(errs, "question frac_add_1", "unbalanced $")


def test_key_term_missing_language():
    errs = broken(lambda d: question(d, "area_rect_word_1")["key_terms"][0]["text"].pop("tr"))
    assert_one_error_containing(errs, "question area_rect_word_1", "key term 'length'", "'tr'")


def test_key_term_inconsistent_across_questions():
    errs = broken(
        lambda d: question(d, "area_rect_word_2")["key_terms"][0]["text"].update(de="Seitenlänge")
    )
    assert_one_error_containing(errs, "key term 'length'.de", "Seitenlänge", "Länge")


def test_translation_status_must_match_text_languages():
    errs = broken(lambda d: question(d, "frac_add_1")["translation_status"].update(ar="machine"))
    assert_one_error_containing(errs, "question frac_add_1", "translation_status")


def test_repair_exercise_must_exist():
    errs = broken(lambda d: d["repairs"][0]["steps"][0]["exercises"].__setitem__(0, "ghost_q"))
    assert_one_error_containing(errs, "repair frac_add step 1", "ghost_q")


def test_entry_needs_text_in_class_language():
    errs = broken(lambda d: d["entries"][1].update(class_language="ar"))
    assert_one_error_containing(errs, "entry entry_rectangle", "class language 'ar'")


@pytest.mark.parametrize("bad", ["not json", "{}"])
def test_cli_fails_on_broken_file(tmp_path, bad, capsys):
    path = tmp_path / "content.json"
    path.write_text(bad, encoding="utf-8")
    schema = tmp_path / "schema.json"
    schema.write_text(json.dumps(SCHEMA), encoding="utf-8")
    assert main([str(path)]) == 1
    assert "ERROR" in capsys.readouterr().err


def test_validate_content_api():
    from pipeline.validate import validate_content

    assert validate_content(V1) == []
    bad = copy.deepcopy(V1)
    question(bad, "frac_add_1")["answer"] = "?"
    assert any("frac_add_1" in e for e in validate_content(bad))


# ------------------------------------------------------------------ v2 sources


def _src(**extra):
    return {
        "name": "Example source, Lesson 1, Problem 2",
        "url": "https://example.org/lesson-1",
        "license": "CC BY 4.0",
        **extra,
    }


def _q(qid, concept_id, answer="12"):
    return {
        "id": qid,
        "concept": concept_id,
        "answer": answer,
        "answer_type": "integer",
        "text": {"en": f"What is {answer}?"},
        "translation_status": {"en": "human"},
        "source": _src(),
    }


def v2_doc():
    return {
        "version": "2.0",
        "concepts": [
            {
                "id": "ccss_3_md_c_7_a",
                "layer": 0,
                "prereqs": [],
                "name": {"en": "Area by tiling"},
                "source": _src(code="3.MD.C.7.a", statement="Find the area of a rectangle."),
            },
            {
                "id": "ccss_3_md_c_7_b",
                "layer": 1,
                "prereqs": ["ccss_3_md_c_7_a"],
                "name": {"en": "Area by multiplying"},
                "source": _src(code="3.MD.C.7.b"),
            },
        ],
        "questions": [
            _q("ccss_3_md_c_7_a_1", "ccss_3_md_c_7_a"),
            _q("ccss_3_md_c_7_a_2", "ccss_3_md_c_7_a", "15"),
            _q("ccss_3_md_c_7_b_1", "ccss_3_md_c_7_b", "24"),
            _q("ccss_3_md_c_7_b_2", "ccss_3_md_c_7_b", "40"),
        ],
        "entries": [
            {
                "id": "entry_area_rect",
                "persona": "learner",
                "concept": "ccss_3_md_c_7_b",
                "class_language": "de",
                "text": {"de": "Wie groß ist 42?", "en": "How big is 42?"},
                "answer": "42",
                "answer_type": "integer",
                "translation_status": {"de": "machine", "en": "human"},
                "source": _src(adapted=True, note="answer computed and verified by code"),
            }
        ],
        "repairs": [],
    }


def test_v2_doc_is_valid():
    doc = v2_doc()
    assert is_v2(doc)
    assert errors_for(doc) == []


@pytest.mark.parametrize(
    "kind,ident",
    [
        ("concepts", "ccss_3_md_c_7_a"),
        ("questions", "ccss_3_md_c_7_b_1"),
        ("entries", "entry_area_rect"),
    ],
)
def test_v2_requires_a_source_everywhere(kind, ident):
    def mutate(d):
        next(x for x in d[kind] if x["id"] == ident).pop("source")

    errs = broken(mutate, v2_doc())
    assert_one_error_containing(errs, ident, "no source")


def test_v1_needs_no_source():
    assert all("source" not in q for q in V1["questions"])
    assert errors_for(V1) == []


@pytest.mark.parametrize(
    "license_",
    ["CC BY-NC-SA 4.0", "CC BY-ND 4.0", "CC BY-NC 4.0", "All rights reserved", "OpenStax"],
)
def test_v2_rejects_disallowed_licences(license_):
    def mutate(d):
        d["questions"][0]["source"]["license"] = license_

    errs = broken(mutate, v2_doc())
    assert_one_error_containing(errs, "question ccss_3_md_c_7_a_1", "licence")


@pytest.mark.parametrize(
    "license_",
    ["CC0", "CC0 1.0", "CC BY 4.0", "CC BY 3.0", "CC BY-SA 4.0", "MIT", "Public Domain"],
)
def test_allowed_licences(license_):
    assert license_problem(license_) is None


def test_licence_is_checked_on_v1_sources_too():
    def mutate(d):
        d["questions"][0]["source"] = _src(license="CC BY-NC 4.0")

    assert_one_error_containing(broken(mutate), "licence", "non-commercial")


def test_v2_source_needs_http_url_and_name():
    errs = broken(lambda d: d["questions"][0]["source"].update(url="ftp://x.org/a"), v2_doc())
    assert_one_error_containing(errs, "schema question ccss_3_md_c_7_a_1", "url")
    errs = broken(lambda d: d["questions"][0]["source"].update(name=""), v2_doc())
    assert_one_error_containing(errs, "schema question ccss_3_md_c_7_a_1", "name")


def test_v2_source_rejects_unknown_fields():
    errs = broken(lambda d: d["entries"][0]["source"].update(author="me"), v2_doc())
    assert_one_error_containing(errs, "schema entry entry_area_rect", "author")


def test_v2_concept_source_needs_its_standard_code():
    errs = broken(lambda d: d["concepts"][1]["source"].pop("code"), v2_doc())
    assert_one_error_containing(errs, "concept ccss_3_md_c_7_b", "standard code")


def test_v2_concept_needs_two_questions():
    errs = broken(lambda d: d["questions"].pop(), v2_doc())
    assert_one_error_containing(errs, "concept ccss_3_md_c_7_b", "1 question(s)", "at least 2")
