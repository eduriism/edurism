import copy
import json
from pathlib import Path

import pytest

from pipeline.validate import main, validate

ROOT = Path(__file__).resolve().parents[2]
CONTENT_PATH = ROOT / "content" / "content.json"
SCHEMA = json.loads((ROOT / "content" / "schema.json").read_text(encoding="utf-8"))
CONTENT = json.loads(CONTENT_PATH.read_text(encoding="utf-8"))


def errors_for(data) -> list[str]:
    return validate(data, SCHEMA).errors


def broken(mutate):
    data = copy.deepcopy(CONTENT)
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


def test_demo_routes_are_present():
    ids = {q["id"] for q in CONTENT["questions"]}
    for cid in [
        "frac_concept",
        "frac_equiv",
        "frac_add",
        "alg_frac",
        "deriv_quotient",
        "int_mul",
        "area_rect",
        "area_rect_word",
    ]:
        assert sum(q["concept"] == cid for q in CONTENT["questions"]) >= 3, cid
    assert {"frac_add_1"} <= ids
    entries = {e["id"]: e for e in CONTENT["entries"]}
    assert entries["entry_derivative"]["concept"] == "deriv_quotient"
    assert entries["entry_rectangle"]["concept"] == "area_rect_word"
    assert "tr" in entries["entry_rectangle"]["text"]
    assert any(
        m == {"answer": "2/7", "misconception": "add_tops_bottoms"}
        for m in question(CONTENT, "frac_add_1")["mistakes"]
    )


def test_nothing_is_marked_human_reviewed():
    """Text written by AI stays 'machine' until a person checks it (see review list)."""
    for item in CONTENT["questions"] + CONTENT["entries"]:
        assert set(item.get("translation_status", {}).values()) <= {"machine"}, item["id"]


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
    errs = broken(lambda d: question(d, "frac_add_1")["translation_status"].update(tr="machine"))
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

    assert validate_content(CONTENT) == []
    bad = copy.deepcopy(CONTENT)
    question(bad, "frac_add_1")["answer"] = "?"
    assert any("frac_add_1" in e for e in validate_content(bad))
