"""pipeline.generate_questions: safe sympy check, question validation, planning, stubbed runs."""

import copy
import json
import re
from fractions import Fraction
from pathlib import Path

import pytest

from pipeline import generate_questions as gen
from pipeline.bedrock import StubBedrockClient, client_error
from pipeline.generate_questions import (
    UnsafeExpression,
    check_question,
    evaluate_solution_expr,
    next_generated_id,
    normalize_key_terms,
    plan_generation,
)

ROOT = Path(__file__).resolve().parents[2]
# Hand-written content as it was before any real pipeline run (content/content.json minus
# generated questions and machine translations), so these tests do not depend on what a run added.
CONTENT_PATH = Path(__file__).parent / "fixtures" / "content_base.json"
CONTENT = json.loads(CONTENT_PATH.read_text(encoding="utf-8"))
FAKE = json.loads(
    (Path(__file__).parent / "fixtures" / "pipeline_fake_bedrock.json").read_text(encoding="utf-8")
)
MODEL = "eu.example.model-v1:0"


def good_question(**changes):
    q = {
        "text": "Calculate $\\frac{1}{3} + \\frac{1}{4}$.",
        "answer": "7/12",
        "answer_type": "fraction",
        "solution_expr": "1/3 + 1/4",
        "key_terms": [],
        "mistakes": [{"answer": "2/7", "misconception": "add_tops_bottoms"}],
    }
    q.update(changes)
    return q


def fake_generator(request):
    """Answers like a model would: questions for the concept named in the prompt."""
    prompt = request["messages"][0]["content"][0]["text"]
    concept = re.search(r"\(id: ([a-z_]+)\)", prompt)[1]
    count = int(re.search(r"Write (\d+) new", prompt)[1])
    fresh = [q for q in FAKE["questions"][concept] if q["text"] not in prompt]
    return {"questions": copy.deepcopy(fresh[:count])}


# ----------------------------------------------------------------------------- sympy check


@pytest.mark.parametrize(
    ("expr", "value"),
    [
        ("1/3 + 1/4", Fraction(7, 12)),
        ("3*2**2", Fraction(12)),
        ("2^3", Fraction(8)),
        ("0.5 * 3", Fraction(3, 2)),
        ("(3/4)/(1/8)", Fraction(6)),
        ("-(2**-3)", Fraction(-1, 8)),
        ("  (19 - 4) / 3 ", Fraction(5)),
        ("0.1 + 0.2", Fraction(3, 10)),  # exact, no float error
    ],
)
def test_solution_expr_accepts_plain_arithmetic(expr, value):
    assert evaluate_solution_expr(expr) == value


@pytest.mark.parametrize(
    "expr",
    [
        "__import__('os').system('echo hi')",
        "__import__('os')",
        "exec('1')",
        "x + 1",
        "sqrt(4)",
        "1/0",
        "0**-1",
        "2**0.5",
        "9**9**9",
        "((((((((999999999999**12)**12)**12)**12)**12)**12)**12)**12)",
        "2 // 3",
        "1e5",
        "[1]",
        "",
        "1 +",
        "1" * 200,
    ],
)
def test_solution_expr_rejects_unsafe_or_non_arithmetic(expr):
    with pytest.raises(UnsafeExpression):
        evaluate_solution_expr(expr)


def test_solution_expr_rejects_non_strings():
    with pytest.raises(UnsafeExpression):
        evaluate_solution_expr(12)


# ----------------------------------------------------------------------------- check_question


def test_good_question_passes():
    assert check_question(good_question(), set()) == []


def test_wrong_solution_expr_is_rejected():
    problems = check_question(good_question(solution_expr="1/3 + 1/5"), set())
    assert any("solution_expr equals 8/15" in p for p in problems)


def test_unsafe_solution_expr_is_rejected():
    problems = check_question(good_question(solution_expr="__import__('os')"), set())
    assert any("solution_expr rejected" in p for p in problems)


@pytest.mark.parametrize(
    ("changes", "fragment"),
    [
        ({"answer": "14/24", "solution_expr": "14/24"}, "lowest terms"),
        ({"answer": "0.5", "answer_type": "integer", "solution_expr": "0.5"}, "not an integer"),
        ({"answer": "3", "answer_type": "fraction", "solution_expr": "3"}, "not written as a fr"),
        ({"answer": "x/2"}, "can't be parsed"),
        ({"mistakes": [{"answer": "14/24", "misconception": "x"}]}, "equals the correct answer"),
        ({"text": "Calculate $\\frac{1}{3} + \\frac{1}{4}."}, "unbalanced $"),
        ({"text": "Add the two fractions together please."}, "no numbers"),
        ({"text": "See https://example.com: $1 + 2$"}, "https://"),
        ({"text": "A charity bakes 3 cakes and 4 pies. How many?"}, "charity"),
    ],
)
def test_bad_questions_are_rejected(changes, fragment):
    problems = check_question(good_question(**changes), set())
    assert any(fragment in p for p in problems), problems


def test_schema_violations_are_rejected():
    q = good_question()
    del q["solution_expr"]
    assert any(p.startswith("schema") for p in check_question(q, set()))
    assert any(p.startswith("schema") for p in check_question("not an object", set()))
    assert check_question(good_question(answer_type="percent"), set())


def test_duplicates_are_rejected():
    existing = {gen.normalize_text("calculate  $\\frac{1}{3} + \\frac{1}{4}$.")}
    assert "duplicate of an existing question" in check_question(good_question(), existing)


def test_key_terms_follow_the_glossary():
    glossary = {"denominator": "denominator", "slope": "slope"}
    text = "Find the slope and the common denominator of $\\frac{1}{2}$ and $\\frac{1}{3}$."
    terms, notes = normalize_key_terms(
        [
            {"id": "gradient", "text": "slope"},  # known word -> glossary id
            {"id": "denominator", "text": "Denominator"},  # known id -> glossary word
            {"id": "hypotenuse", "text": "hypotenuse"},  # not in the text -> dropped
        ],
        text,
        glossary,
    )
    assert terms == [
        {"id": "slope", "text": {"en": "slope"}},
        {"id": "denominator", "text": {"en": "denominator"}},
    ]
    assert notes and "hypotenuse" in notes[0]


# ----------------------------------------------------------------------------- planning + ids


def test_gap_fill_is_the_default_and_skips_repair_exercises():
    plan = plan_generation(CONTENT, [])
    # frac_add has 5 questions but 2 are repair exercises -> 3 diagnosis questions, not a gap
    assert plan == [("frac_div", 3), ("lin_eq", 3), ("func_linear", 3)]


def test_gap_fill_counts_earlier_generated_questions():
    earlier = [{"id": "frac_div_g1", "concept": "frac_div"}]
    assert ("frac_div", 2) in plan_generation(CONTENT, earlier)


def test_all_and_concepts_and_add():
    plan_all = plan_generation(CONTENT, [], all_concepts=True, per_concept=4)
    assert plan_all[:3] == [("frac_div", 4), ("lin_eq", 4), ("func_linear", 4)]  # gaps first
    assert len(plan_all) == len(CONTENT["concepts"])
    assert plan_generation(CONTENT, [], concepts=["powers", "frac_div"], add=2) == [
        ("frac_div", 2),
        ("powers", 2),
    ]
    assert plan_generation(CONTENT, [], concepts=["powers"]) == []  # already has 3
    with pytest.raises(ValueError, match="unknown concept"):
        plan_generation(CONTENT, [], concepts=["nope"])


def test_generated_ids_never_collide():
    used = {"frac_div_g1", "frac_div_g3", "frac_add_1", "frac_div_x"}
    assert next_generated_id("frac_div", used) == "frac_div_g4"
    assert next_generated_id("frac_div", used) == "frac_div_g5"
    assert next_generated_id("lin_eq", used) == "lin_eq_g1"
    assert next_generated_id("frac", {"frac_div_g9"}) == "frac_g1"  # prefix is not the concept


# ----------------------------------------------------------------------------- runs (stubbed)


def make_state(client, content=CONTENT, generated=()):
    return gen.RunState(
        content=content,
        generated=list(generated),
        glossary={"slope": "slope"},
        used_ids={q["id"] for q in content["questions"]},
        client=client,
        model_id=MODEL,
    )


def test_rejected_items_are_regenerated_once_with_feedback():
    good = FAKE["questions"]["frac_div"]
    bad = dict(good[2], solution_expr="(3/4)*(1/8)")  # wrong: 3/32, not 6
    replies = [{"questions": [good[0], good[1], bad]}, {"questions": [good[2]]}]
    client = StubBedrockClient(lambda req: replies.pop(0))
    state = make_state(client)

    accepted = gen.generate_for_concept(state, "frac_div", 3)

    assert [q["id"] for q in accepted] == ["frac_div_g1", "frac_div_g2", "frac_div_g3"]
    assert len(client.calls) == 2
    retry_prompt = client.calls[1]["messages"][0]["content"][0]["text"]
    assert "Write 1 new" in retry_prompt and "solution_expr equals 3/32" in retry_prompt
    assert len(state.rejects) == 1
    q = accepted[2]
    assert q["solution_expr"] == "(3/4)/(1/8)" and q["translation_status"] == {"en": "machine"}


def test_only_one_retry_then_shortfall():
    bad = good_question(solution_expr="1")
    client = StubBedrockClient(lambda req: {"questions": [bad, bad, bad]})
    state = make_state(client)
    assert gen.generate_for_concept(state, "frac_div", 3) == []
    assert len(client.calls) == 2


def test_bedrock_failure_is_recorded_and_the_run_continues():
    client = StubBedrockClient(lambda req: client_error("AccessDeniedException", 403))
    state = make_state(client)
    assert gen.generate_for_concept(state, "frac_div", 3) == []
    assert state.failures and state.failures[0]["concept"] == "frac_div"
    assert len(client.calls) == 1


def test_cli_end_to_end_with_stub(tmp_path, monkeypatch):
    monkeypatch.setenv("BEDROCK_MODEL_ID", MODEL)
    client = StubBedrockClient(fake_generator)
    out_dir = tmp_path / "out"

    rc = gen.main(["--content", str(CONTENT_PATH), "--out-dir", str(out_dir)], client=client)

    assert rc == 0
    data = json.loads((out_dir / "questions_en.json").read_text(encoding="utf-8"))
    ids = [q["id"] for q in data["questions"]]
    assert ids == [f"{c}_g{n}" for c in ("frac_div", "lin_eq", "func_linear") for n in (1, 2, 3)]
    assert len(client.calls) == 3
    slope_q = next(q for q in data["questions"] if q.get("key_terms"))
    assert slope_q["key_terms"] == [{"id": "slope", "text": {"en": "slope"}}]
    (log_file,) = (out_dir / "logs").glob("generate-*.json")
    log = json.loads(log_file.read_text(encoding="utf-8"))
    assert log["usage"]["calls"] == 3 and log["usage"]["input_tokens"] == 300

    # a second gap-fill run has nothing left to do
    assert gen.main(["--content", str(CONTENT_PATH), "--out-dir", str(out_dir)], client=client) == 0
    assert len(client.calls) == 3


def test_cli_dry_run_makes_no_calls_and_writes_nothing(tmp_path, capsys):
    client = StubBedrockClient(fake_generator)
    rc = gen.main(
        ["--dry-run", "--content", str(CONTENT_PATH), "--out-dir", str(tmp_path)], client=client
    )
    assert rc == 0
    assert client.calls == []
    assert list(tmp_path.iterdir()) == []
    assert "frac_div" in capsys.readouterr().out


def test_cli_without_model_id_fails_clearly(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("BEDROCK_MODEL_ID", raising=False)
    client = StubBedrockClient(fake_generator)
    rc = gen.main(["--content", str(CONTENT_PATH), "--out-dir", str(tmp_path)], client=client)
    assert rc == 1
    assert "BEDROCK_MODEL_ID" in capsys.readouterr().err
    assert client.calls == []
