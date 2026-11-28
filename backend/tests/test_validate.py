import copy
import json
import re
from pathlib import Path

import pytest

from pipeline.validate import ccss_id, is_v2, license_problem, main, validate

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


@v2_only
def test_v2_concepts_come_from_the_standards_graph():
    for c in CONTENT["concepts"]:
        assert c["id"] == ccss_id(c["source"]["code"]), c["id"]
        assert c["statement"]["en"] == c["source"]["statement"], c["id"]


@v2_only
def test_v2_covered_topics_have_entries_with_answers():
    entries = {e["id"]: e for e in CONTENT["entries"]}
    assert {"entry_cond_prob", "entry_linear_eq", "entry_area_rect"} <= set(entries)
    for e in entries.values():
        assert e.get("answer") and e["class_language"] in e["text"], e["id"]
    assert {t["entry_id"] for t in CONTENT["topics"]} == set(entries)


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


# ------------------------------------------------------------------ v2 rules


def _src(**extra):
    return {
        "name": "Example source, Lesson 1, Problem 2",
        "url": "https://example.org/lesson-1",
        "license": "CC BY 4.0",
        "adapted": False,
        **extra,
    }


def _q(qid, answer="12"):
    return {
        "id": qid,
        "concept": qid.rsplit("_", 1)[0],
        "answer": answer,
        "answer_type": "integer",
        "text": {"en": f"What is {answer}?", "de": f"Was ist {answer}?"},
        "translation_status": {"en": "human", "de": "machine"},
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
                "name": {"en": "Area by tiling", "de": "Fläche durch Auslegen"},
                "statement": {"en": "Find the area of a rectangle.", "de": "Finde die Fläche."},
                "translation_status": {"en": "human", "de": "machine"},
                "source": _src(code="3.MD.C.7.a", statement="Find the area of a rectangle."),
            },
            {
                "id": "ccss_3_md_c_7_b",
                "layer": 1,
                "prereqs": ["ccss_3_md_c_7_a"],
                "name": {"en": "Area by multiplying"},
                "statement": {"en": "Multiply side lengths."},
                "translation_status": {"en": "human"},
                "source": _src(code="3.MD.C.7.b", statement="Multiply side lengths."),
            },
        ],
        "questions": [
            _q("ccss_3_md_c_7_a_1"),
            _q("ccss_3_md_c_7_a_2", "15"),
            _q("ccss_3_md_c_7_b_1", "24"),
            _q("ccss_3_md_c_7_b_2", "40"),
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
        "topics": [
            {
                "entry_id": "entry_area_rect",
                "title": {"en": "Area of rectangles", "de": "Flächeninhalt von Rechtecken"},
                "aliases": {"en": ["area", "rectangle"], "de": ["Fläche"]},
                "translation_status": {"en": "human", "de": "machine"},
            }
        ],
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
    [
        "CC BY-NC-SA 4.0",
        "CC BY-ND 4.0",
        "CC BY-NC 4.0",
        "CC BY 2.0",
        "CC BY-SA 3.0",
        "cc by 4.0",
        "All rights reserved",
    ],
)
def test_v2_rejects_disallowed_licences(license_):
    def mutate(d):
        d["questions"][0]["source"]["license"] = license_

    errs = broken(mutate, v2_doc())
    assert_one_error_containing(errs, "question ccss_3_md_c_7_a_1", "licence")


@pytest.mark.parametrize(
    "license_",
    [
        "CC0",
        "CC0 1.0",
        "CC BY 3.0",
        "CC BY 4.0",
        "CC BY-SA 4.0",
        "MIT",
        "Public Domain",
        "US Public Domain",
    ],
)
def test_allowed_licences(license_):
    assert license_problem(license_) is None


@pytest.mark.parametrize(
    "url",
    [
        "https://tasks.illustrativemathematics.org/content-standards/3/MD/C/7/tasks/1",
        "https://www.engageny.org/resource/grade-3-mathematics",
        "https://openstax.org/books/prealgebra",
    ],
)
def test_banned_sources_are_rejected(url):
    errs = broken(lambda d: d["questions"][0]["source"].update(url=url), v2_doc())
    assert_one_error_containing(errs, "question ccss_3_md_c_7_a_1", "banned")


def test_licence_is_checked_on_v1_sources_too():
    def mutate(d):
        d["questions"][0]["source"] = _src(license="CC BY-NC 4.0")

    assert_one_error_containing(broken(mutate), "licence", "non-commercial")


def test_v2_source_needs_https_url_name_and_adapted():
    errs = broken(lambda d: d["questions"][0]["source"].update(url="http://x.org/a"), v2_doc())
    assert_one_error_containing(errs, "schema question ccss_3_md_c_7_a_1", "url")
    errs = broken(lambda d: d["questions"][0]["source"].update(name=""), v2_doc())
    assert_one_error_containing(errs, "schema question ccss_3_md_c_7_a_1", "name")
    errs = broken(lambda d: d["questions"][0]["source"].pop("adapted"), v2_doc())
    assert_one_error_containing(errs, "schema question ccss_3_md_c_7_a_1", "adapted")


def test_v2_source_rejects_unknown_fields():
    errs = broken(lambda d: d["entries"][0]["source"].update(author="me"), v2_doc())
    assert_one_error_containing(errs, "schema entry entry_area_rect", "author")


def test_v2_concept_needs_its_standard_code_and_matching_id():
    errs = broken(lambda d: d["concepts"][1]["source"].pop("code"), v2_doc())
    assert_one_error_containing(errs, "concept ccss_3_md_c_7_b", "standard code")
    errs = broken(lambda d: d["concepts"][1]["source"].update(code="3.MD.C.7.c"), v2_doc())
    assert_one_error_containing(errs, "concept ccss_3_md_c_7_b", "ccss_3_md_c_7_c")


def test_ccss_id():
    assert ccss_id("7.SP.C.5") == "ccss_7_sp_c_5"
    assert ccss_id("HSS-CP.A.3") == "ccss_hss_cp_a_3"
    assert ccss_id("8.EE.C.7.b") == "ccss_8_ee_c_7_b"


def test_v2_concept_needs_a_statement_matching_the_source():
    errs = broken(lambda d: d["concepts"][1].pop("statement"), v2_doc())
    assert_one_error_containing(errs, "concept ccss_3_md_c_7_b", "no statement")
    errs = broken(lambda d: d["concepts"][0]["statement"].update(en="Other."), v2_doc())
    assert_one_error_containing(errs, "concept ccss_3_md_c_7_a", "source.statement")
    errs = broken(lambda d: d["concepts"][0]["statement"].pop("de"), v2_doc())
    assert_one_error_containing(errs, "concept ccss_3_md_c_7_a", "different languages")


def test_v2_question_id_is_concept_and_number():
    errs = broken(lambda d: d["questions"][0].update(id="area_q1"), v2_doc())
    assert_one_error_containing(errs, "question area_q1", "ccss_3_md_c_7_a_<n>")


def test_v2_concept_needs_two_questions():
    errs = broken(lambda d: d["questions"].pop(), v2_doc())
    assert_one_error_containing(errs, "concept ccss_3_md_c_7_b", "1 question(s)", "at least 2")


def test_v2_entry_needs_an_answer():
    def mutate(d):
        d["entries"][0].pop("answer")
        d["entries"][0].pop("answer_type")

    errs = broken(mutate, v2_doc())
    assert_one_error_containing(errs, "entry entry_area_rect", "no answer")


def test_v2_orphan_concept():
    def mutate(d):
        d["concepts"][1]["prereqs"] = []
        d["concepts"][1]["layer"] = 0

    errs = broken(mutate, v2_doc())
    assert_one_error_containing(errs, "concept ccss_3_md_c_7_a", "orphan")


def test_v2_english_is_human_source_text():
    errs = broken(lambda d: d["questions"][0]["translation_status"].update(en="machine"), v2_doc())
    assert_one_error_containing(errs, "question ccss_3_md_c_7_a_1", "translation_status.en")


def test_v2_english_is_the_reference_language():
    # the German text drops a number: reported against English, not the other way round
    errs = broken(lambda d: d["questions"][0]["text"].update(de="Was ist das?"), v2_doc())
    assert_one_error_containing(errs, "question ccss_3_md_c_7_a_1", "text.de", "differ from en")


def test_topics_must_name_an_entry_once():
    errs = broken(lambda d: d["topics"][0].update(entry_id="entry_nope"), v2_doc())
    assert_one_error_containing(errs, "topic entry_nope", "unknown entry")
    assert_one_error_containing(errs, "entry entry_area_rect", "no topic")
    errs = broken(lambda d: d["topics"].append(copy.deepcopy(d["topics"][0])), v2_doc())
    assert_one_error_containing(errs, "topic entry_area_rect", "more than one")


def test_topic_needs_aliases_for_every_title_language():
    errs = broken(lambda d: d["topics"][0]["aliases"].pop("de"), v2_doc())
    assert_one_error_containing(errs, "topic entry_area_rect", "aliases missing")
    errs = broken(lambda d: d["topics"][0]["aliases"].pop("en"), v2_doc())
    assert_one_error_containing(errs, "schema", "en")


def test_concept_and_topic_status_cover_their_languages():
    errs = broken(lambda d: d["concepts"][0]["translation_status"].pop("de"), v2_doc())
    assert_one_error_containing(errs, "concept ccss_3_md_c_7_a", "translation_status")
    errs = broken(lambda d: d["topics"][0]["translation_status"].pop("de"), v2_doc())
    assert_one_error_containing(errs, "topic entry_area_rect", "translation_status")


BS = chr(92)


def test_v2_table_labels_may_be_translated_but_numbers_may_not():
    table_en = (
        "Pick one. $" + BS + "begin{array}{l|c} " + BS + "text{apple} & 4 " + BS + "end{array}$"
    )
    table_de = "Wähle. $" + BS + "begin{array}{l|c} " + BS + "text{Apfel} & 4 " + BS + "end{array}$"

    def mutate(d, de=table_de):
        q = d["questions"][0]
        q["text"] = {"en": table_en, "de": de}
        q["answer"] = "12"

    assert broken(mutate, v2_doc()) == []
    errs = broken(lambda d: mutate(d, table_de.replace("& 4", "& 5")), v2_doc())
    assert_one_error_containing(errs, "question ccss_3_md_c_7_a_1", "text.de", "math differs")


def test_v2_translator_notes_are_rejected():
    note = "Was ist 12?" + chr(10) + "Hinweis: " + BS + "text{a} -> " + BS + "text{b}"
    errs = broken(lambda d: d["questions"][0]["text"].update(de=note), v2_doc())
    for fragment in ("LaTeX commands outside", "arrow", "line breaks"):
        assert_one_error_containing(errs, "question ccss_3_md_c_7_a_1", "text.de", fragment)


def test_v2_numeric_table_labels_must_stay_in_place():
    def table(a, b, word="Pick."):
        return (word + " $" + BS + "begin{array}{l|cc} & " + BS + "text{" + a + "} & " + BS
                + "text{" + b + "} " + BS + "end{array}$")  # fmt: skip

    def mutate(d, de):
        q = d["questions"][0]
        q["text"] = {"en": table("2016", "2017") + " 12", "de": de + " 12"}

    assert broken(lambda d: mutate(d, table("2016", "2017", "Wähle.")), v2_doc()) == []
    errs = broken(lambda d: mutate(d, table("2017", "2016", "Wähle.")), v2_doc())
    assert_one_error_containing(errs, "question ccss_3_md_c_7_a_1", "text.de", "math differs")


# ------------------------------------------------------------------ v2: shared translation checks


def test_v2_translation_checks_catch_a_sign_flip_in_prose():
    def mutate(d):
        q = d["questions"][0]
        q["text"] = {"en": "The temperature is -5 degrees.", "de": "Die Temperatur ist 5 Grad."}

    errs = broken(mutate, v2_doc())
    assert_one_error_containing(errs, "question ccss_3_md_c_7_a_1", "text.de", "numbers")


def test_v2_translation_checks_catch_a_missing_key_term():
    def mutate(d):
        q = d["questions"][0]
        q["text"] = {
            "en": "Find the area of 12 squares.",
            "de": "Finde die Größe von 12 Quadraten.",
        }
        q["key_terms"] = [{"id": "area", "text": {"en": "area", "de": "Flächeninhalt"}}]

    errs = broken(mutate, v2_doc())
    assert_one_error_containing(errs, "question ccss_3_md_c_7_a_1", "text.de", "key term 'area'")


def test_v2_translation_checks_catch_an_answer_leak():
    def mutate(d):
        q = d["questions"][0]
        q["answer"] = "7/12"
        q["answer_type"] = "fraction"
        q["text"] = {"en": "Add 1/3 and 1/4.", "de": "Addiere 1/3 und 1/4 (das ist 7/12)."}

    errs = broken(mutate, v2_doc())
    assert_one_error_containing(
        errs, "question ccss_3_md_c_7_a_1", "text.de", "contains the answer"
    )


def test_v2_translation_checks_run_on_concept_names_and_topic_titles():
    errs = broken(lambda d: d["concepts"][0]["name"].update(de="Area by tiling"), v2_doc())
    assert_one_error_containing(errs, "concept ccss_3_md_c_7_a", "name.de", "not translated")
    errs = broken(lambda d: d["topics"][0]["title"].update(de="Area of rectangles"), v2_doc())
    assert_one_error_containing(errs, "topic entry_area_rect", "title.de", "not translated")


# ------------------------------------------------------------------ v2-only rules (contract 7b/7d)


@pytest.mark.parametrize(
    "mutate,fragment",
    [
        (lambda d: d["concepts"][0].pop("translation_status"), "no translation_status"),
        (lambda d: d["concepts"][0]["translation_status"].update(en="machine"), "en is 'machine'"),
        (lambda d: d["topics"][0].pop("translation_status"), "no translation_status"),
        (lambda d: d["topics"][0]["translation_status"].update(en="machine"), "en is 'machine'"),
        (lambda d: d["concepts"][0]["source"].pop("statement"), "source has no statement"),
        (lambda d: d["concepts"][0]["source"].pop("code"), "no standard code"),
        (lambda d: d["concepts"][0]["source"].update(adapted=True, note="x"), "adapted must be"),
        (lambda d: d["entries"][0]["source"].pop("note"), "adapted but has no note"),
        (lambda d: d["questions"][0]["source"].update(adapted=True, note=" "), "has no note"),
    ],
    ids=[
        "concept_status_missing",
        "concept_status_en_machine",
        "topic_status_missing",
        "topic_status_en_machine",
        "concept_source_statement_missing",
        "concept_source_code_missing",
        "concept_source_adapted",
        "entry_adapted_without_note",
        "question_adapted_blank_note",
    ],
)
def test_v2_only_rules(mutate, fragment):
    assert_one_error_containing(broken(mutate, v2_doc()), fragment)


def test_v2_rules_do_not_apply_to_v1():
    assert errors_for(V1) == []
