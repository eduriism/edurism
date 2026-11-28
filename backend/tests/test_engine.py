"""Reference engine tests (docs/BUILD_PLAN.md 1.3).

Tests that take `content` run on the A4 fixture and on the real content/content.json, with cases
derived from the content (no hard-coded ids). Tests on demo routes and fixed ids take
`fixture_content` (the v1 A4 fixture)."""

import copy
import json
import math
from pathlib import Path

import pytest

from engine.engine import (
    GUESS,
    MAX_QUESTIONS,
    P_KNOWN,
    P_LANG,
    STOP_CONFIDENCE,
    Ask,
    Engine,
    is_mastered,
    p_correct,
    prereq_closures,
    repair_exercise_ids,
)
from engine.simulate import SimulatedLearner, run_diagnosis

BACKEND = Path(__file__).resolve().parents[1]
FIXTURE_PATH = BACKEND / "tests" / "fixtures" / "engine_content.json"
REAL_PATH = BACKEND.parent / "content" / "content.json"
CASES = json.loads((BACKEND / "tests" / "fixtures" / "parity_cases.json").read_text("utf-8"))[
    "cases"
]
DEMO_SEED = 2026


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(
    scope="module",
    params=[
        pytest.param(FIXTURE_PATH, id="fixture"),
        pytest.param(
            REAL_PATH,
            id="real",
            marks=pytest.mark.skipif(
                not REAL_PATH.exists(), reason="content/content.json not present in this checkout"
            ),
        ),
    ],
)
def content(request) -> dict:
    return _load(request.param)


@pytest.fixture(scope="module")
def fixture_content() -> dict:
    return _load(FIXTURE_PATH)


def _leo(seed=DEMO_SEED, think="en", root="frac_add", barrier=False):
    return {
        "seed": seed,
        "entry_id": "entry_derivative",
        "think_lang": think,
        "class_lang": "de",
        "learner": {"root": root, "lang_barrier": barrier},
    }


def _rect(seed=DEMO_SEED, think="tr", root="none", barrier=True):
    return {
        "seed": seed,
        "entry_id": "entry_rectangle",
        "think_lang": think,
        "class_lang": "de",
        "learner": {"root": root, "lang_barrier": barrier},
    }


def _deep_entry(content) -> str:
    """The entry with the longest route (most concepts to diagnose)."""
    return max(
        content["entries"], key=lambda e: len(Engine(content, e["id"], "en", "de", 0).concepts)
    )["id"]


def _generic_cases(content, per_entry=20):
    """Cases for every entry: every root of its route plus "none", both barrier flags."""
    cases = []
    for e in content["entries"]:
        roots = [*Engine(content, e["id"], "en", "de", 0).concepts, "none"]
        for seed in range(per_entry):
            cases.append(
                {
                    "seed": seed,
                    "entry_id": e["id"],
                    "think_lang": ("en", "tr")[seed % 2],
                    "class_lang": "de",
                    "learner": {"root": roots[seed % len(roots)], "lang_barrier": seed % 3 == 0},
                }
            )
    return cases


def _run_engine(content, case, has_text=None):
    """Run a case and return (engine, list of posteriors after each answer)."""
    eng = Engine(
        content, case["entry_id"], case["think_lang"], case["class_lang"], case["seed"], has_text
    )
    learner = SimulatedLearner(
        content, case["learner"]["root"], case["learner"]["lang_barrier"], case["seed"]
    )
    posts = [eng.posterior()]
    while (ask := eng.next()) is not None:
        eng.answer(ask, learner.answer(ask))
        posts.append(eng.posterior())
    return eng, posts


# ---- demo routes -------------------------------------------------------------------------------


def test_leo_demo_seed_finds_frac_add(fixture_content):
    content = fixture_content
    trace = run_diagnosis(content, _leo())
    assert trace["result"]["outcome"] == "concept"
    assert trace["result"]["root"] == "frac_add"
    assert trace["result"]["questions_asked"] <= MAX_QUESTIONS


def test_rectangle_demo_seed_is_language(fixture_content):
    content = fixture_content
    trace = run_diagnosis(content, _rect())
    assert trace["result"]["outcome"] == "language"
    assert trace["result"]["root"] is None
    assert trace["result"]["language_barrier"] is True
    assert trace["result"]["confidence"] >= STOP_CONFIDENCE


def test_rectangle_language_result_has_blocking_words(fixture_content):
    content = fixture_content
    eng, _ = _run_engine(content, _rect())
    res = eng.result()
    entry = next(e for e in content["entries"] if e["id"] == "entry_rectangle")
    entry_terms = [t["id"] for t in entry.get("key_terms", [])]
    assert entry_terms and set(entry_terms) <= set(res.blocking_term_ids)
    assert len(res.blocking_term_ids) == len(set(res.blocking_term_ids))


# ---- invariants over all parity cases and many seeds ------------------------------------------


def _all_cases():
    cases = list(CASES)
    for seed in range(40):
        roots = ["none", "frac_add", "alg_frac", "frac_equiv"]
        cases.append(_leo(seed=seed, root=roots[seed % 4], barrier=seed % 3 == 0))
        cases.append(_rect(seed=seed, root=["none", "area_rect"][seed % 2], barrier=seed % 2 == 0))
    return cases


def test_invariants_on_many_runs(content):
    repairs = repair_exercise_ids(content)
    is_fixture = any(e["id"] == "entry_derivative" for e in content["entries"])
    for case in _generic_cases(content) + (_all_cases() if is_fixture else []):
        eng, posts = _run_engine(content, case)
        hist = eng.history()
        # stop rule
        assert len(hist) <= MAX_QUESTIONS
        assert eng.done() and eng.next() is None
        top_id, top_p = eng.top()
        if len(hist) < MAX_QUESTIONS:
            assert top_p >= STOP_CONFIDENCE or all(
                any(h.ask == a for h in hist) for a in eng.actions
            )
        # posterior is a distribution after every step
        for post in posts:
            assert abs(sum(post.values()) - 1.0) <= 1e-12
            assert all(p > 0 for p in post.values())
        # each action at most once, no repair exercises
        asks = [h.ask for h in hist]
        assert len(asks) == len(set(asks))
        assert not any(a.question_id in repairs for a in asks)
        # result consistent with the top hypothesis
        res = eng.result()
        assert res.questions_asked == len(hist)
        assert res.confidence == top_p
        root, flag = top_id.split("|")
        assert res.root == (None if root == "none" else root)
        assert res.language_barrier == (flag == "1")


def test_determinism_same_seed_same_trace(content):
    for case in _generic_cases(content, per_entry=7):
        assert run_diagnosis(content, case) == run_diagnosis(copy.deepcopy(content), case)


def test_different_seeds_can_differ(content):
    deep = _deep_entry(content)
    cases = [{**c, "seed": s} for s, c in enumerate([_generic_cases(content, 1)[0]] * 10)]
    cases = [{**c, "entry_id": deep, "learner": {"root": "none", "lang_barrier": False}}
             for c in cases]  # fmt: skip
    traces = {json.dumps(run_diagnosis(content, c)["steps"]) for c in cases}
    assert len(traces) > 1


# ---- hypotheses ---------------------------------------------------------------------------------


def test_hypothesis_order_is_content_order_root_major(content):
    eng = Engine(content, _deep_entry(content), "en", "de", 1)
    concept_order = [c["id"] for c in content["concepts"]]
    assert eng.concepts == sorted(eng.concepts, key=concept_order.index)
    expected = [f"{r}|{b}" for r in [*eng.concepts, "none"] for b in (0, 1)]
    assert eng.hypotheses == expected
    assert list(eng.posterior()) == expected


def test_hypotheses_are_the_entry_route(fixture_content):
    eng = Engine(fixture_content, "entry_derivative", "en", "de", 1)
    assert "deriv_quotient" in eng.concepts and "frac_add" in eng.concepts
    assert "area_rect" not in eng.concepts and "lin_eq" not in eng.concepts


def test_prior_is_uniform(content):
    eng = Engine(content, content["entries"][-1]["id"], "tr", "de", 1)
    post = eng.posterior()
    assert len(set(post.values())) == 1
    assert next(iter(post.values())) == 1.0 / len(post)


def test_think_equals_class_only_no_barrier_hypotheses(content):
    eng = Engine(content, _deep_entry(content), "de", "de", 1)
    assert all(h.endswith("|0") for h in eng.hypotheses)
    assert len(eng.hypotheses) == len(eng.concepts) + 1
    assert all(a.lang == "class" for a in eng.actions)
    assert eng.result().p_language_barrier == 0.0


# ---- actions ------------------------------------------------------------------------------------


def test_actions_content_order_class_before_think_and_text_exists(content):
    eng = Engine(content, _deep_entry(content), "tr", "de", 1)
    qs = {q["id"]: q for q in content["questions"]}
    order = [q["id"] for q in content["questions"]]
    acts = eng.actions
    assert acts == sorted(acts, key=lambda a: (order.index(a.question_id), a.lang != "class"))
    for a in acts:
        assert qs[a.question_id]["concept"] in eng.concepts
        if a.lang == "think":
            assert "tr" in qs[a.question_id]["text"]
            assert Ask(a.question_id, "class") in acts
    # every eligible question has its class action; think exactly when tr text exists
    repairs = repair_exercise_ids(content)
    for qid, q in qs.items():
        eligible = q["concept"] in eng.concepts and qid not in repairs
        assert (Ask(qid, "class") in acts) == eligible
        assert (Ask(qid, "think") in acts) == (eligible and "tr" in q["text"])


def test_repair_exercises_are_never_actions(fixture_content):
    content = fixture_content
    repairs = repair_exercise_ids(content)
    assert repairs, "content should have repair exercises for this test to mean anything"
    for entry in content["entries"]:
        for think in ("en", "tr", "de"):
            eng = Engine(content, entry["id"], think, "de", 1)
            assert not {a.question_id for a in eng.actions} & repairs


def test_has_text_hook_is_honoured(fixture_content):
    calls = []

    def class_only(qid, lang):
        calls.append(lang)
        return lang == "de"

    eng = Engine(fixture_content, "entry_derivative", "en", "de", 1, has_text=class_only)
    assert eng.actions and all(a.lang == "class" for a in eng.actions)
    # asked for the class language, then the think language, per question (as in TS)
    assert calls and calls[:2] == ["de", "en"] and set(calls) == {"de", "en"}
    eng = Engine(fixture_content, "entry_derivative", "en", "de", 1, has_text=lambda q, lang: False)
    assert eng.actions == []

    # a cached translation for a language not in content.json enables think actions
    eng = Engine(fixture_content, "entry_derivative", "uk", "de", 1, has_text=lambda q, lang: True)
    assert sum(a.lang == "think" for a in eng.actions) == sum(
        a.lang == "class" for a in eng.actions
    )
    # default hook: no 'uk' text anywhere -> no think actions, but barrier hypotheses still exist
    eng = Engine(fixture_content, "entry_derivative", "uk", "de", 1)
    assert all(a.lang == "class" for a in eng.actions)
    assert any(h.endswith("|1") for h in eng.hypotheses)


def test_answer_rejects_unknown_and_repeated_actions(fixture_content):
    eng = Engine(fixture_content, "entry_derivative", "en", "de", 1)
    with pytest.raises(ValueError):
        eng.answer(Ask("frac_add_r1", "class"), True)  # repair exercise
    with pytest.raises(ValueError):
        eng.answer(Ask("area_rect_1", "class"), True)  # outside C
    ask = eng.next()
    eng.answer(ask, False)
    with pytest.raises(ValueError):
        eng.answer(ask, False)


# ---- RNG consumption ----------------------------------------------------------------------------


def test_rng_called_exactly_once_per_next(content):
    eng = Engine(content, _deep_entry(content), "en", "de", DEMO_SEED)
    inner = eng._rng
    count = [0]

    def counting():
        count[0] += 1
        return inner()

    eng._rng = counting
    learner = SimulatedLearner(content, eng.concepts[0], False, DEMO_SEED)
    selections = 0
    while True:
        before = count[0]
        ask = eng.next()
        if ask is None:
            assert count[0] == before  # stopped: no RNG draw
            break
        assert count[0] == before + 1
        assert eng.next() == ask and count[0] == before + 1  # pending ask, idempotent
        selections += 1
        eng.answer(ask, learner.answer(ask))
    assert count[0] == selections == len(eng.history())


def test_single_candidate_still_draws_rng(fixture_content):
    # Content with a single eligible question and think == class -> exactly one action.
    content = copy.deepcopy(fixture_content)
    content["questions"] = [q for q in content["questions"] if q["id"] == "int_mul_1"]
    content["repairs"] = []
    eng = Engine(content, "entry_rectangle", "de", "de", 5)
    assert eng.actions == [Ask("int_mul_1", "class")]
    inner = eng._rng
    count = [0]

    def counting():
        count[0] += 1
        return inner()

    eng._rng = counting
    assert eng.next() == Ask("int_mul_1", "class")
    assert count[0] == 1
    eng.answer(Ask("int_mul_1", "class"), True)
    # no action left -> done, next() is None
    assert eng.done() and eng.next() is None and count[0] == 1


def test_no_actions_at_all(fixture_content):
    content = copy.deepcopy(fixture_content)
    content["questions"] = []
    content["repairs"] = []
    eng = Engine(content, "entry_derivative", "en", "de", 1)
    assert eng.actions == []
    assert eng.done()
    assert eng.next() is None
    res = eng.result()
    assert res.questions_asked == 0
    assert res.confidence == 1.0 / len(eng.hypotheses)
    # nothing asked: no diagnosis is claimed (not "concept", not "none" = no gap found)
    assert res.outcome == "unknown"
    assert res.root is None and res.language_barrier is False
    assert res.mastered == [] and res.blocking_term_ids == []


def test_no_class_language_text_means_no_class_actions(fixture_content):
    eng = Engine(fixture_content, "entry_derivative", "fr", "fr", 1)  # nothing is in French
    assert eng.actions == []
    assert eng.result().outcome == "unknown"
    eng = Engine(fixture_content, "entry_derivative", "en", "fr", 1)
    assert eng.actions and all(a.lang == "think" for a in eng.actions)


def test_answer_without_next_consumes_the_rng_like_next(fixture_content):
    live = Engine(fixture_content, "entry_derivative", "en", "de", 7)
    replay = Engine(fixture_content, "entry_derivative", "en", "de", 7)
    for correct in [False, True, False, True]:
        ask = live.next()
        if ask is None:
            break
        live.answer(ask, correct)
        replay.answer(ask, correct)  # no next() call
    assert replay.history() == live.history()
    assert replay.next() == live.next()
    assert replay.posterior() == live.posterior()


# ---- maths --------------------------------------------------------------------------------------


def test_likelihood_table():
    assert p_correct(False, "class", False) == GUESS == 0.08
    assert p_correct(False, "think", True) == GUESS
    assert p_correct(True, "class", True) == P_LANG == 0.30
    assert p_correct(True, "think", True) == P_KNOWN == 0.9
    assert p_correct(True, "class", False) == 0.9
    assert p_correct(True, "think", False) == 0.9


def test_mastery_is_transitive(fixture_content):
    cl = prereq_closures(fixture_content)
    assert not is_mastered("deriv_quotient", "frac_add", cl)  # via alg_frac
    assert not is_mastered("frac_add", "frac_add", cl)
    assert not is_mastered("alg_frac", "frac_concept", cl)  # via frac_add -> frac_equiv
    assert is_mastered("frac_equiv", "frac_add", cl)
    assert is_mastered("deriv_power", "frac_add", cl)
    assert all(is_mastered(c, "none", cl) for c in cl)


def test_bayes_update_matches_hand_computation(fixture_content):
    eng = Engine(fixture_content, "entry_rectangle", "tr", "de", 3)
    # C = int_mul, area_rect, area_rect_word -> 8 hypotheses
    assert eng.concepts == ["int_mul", "area_rect", "area_rect_word"]
    eng.answer(Ask("area_rect_word_1", "class"), False)
    # wrong-likelihoods per hypothesis (root-major, |0 then |1)
    wrong = [0.92, 0.92, 0.92, 0.92, 0.92, 0.92, 0.1, 0.7]
    total = sum(w / 8 for w in wrong)
    expected = [(w / 8) / total for w in wrong]
    for got, exp in zip(eng.posterior().values(), expected, strict=True):
        assert math.isclose(got, exp, rel_tol=0, abs_tol=1e-15)


def test_information_gain_is_nonnegative(fixture_content):
    eng = Engine(fixture_content, "entry_rectangle", "tr", "de", 3)
    assert all(g >= -1e-12 for _, g in eng.information_gains())


def test_result_mapping_and_mastered(fixture_content):
    eng, _ = _run_engine(fixture_content, _leo())
    res = eng.result()
    assert res.outcome == "concept"
    cl = prereq_closures(fixture_content)
    assert res.mastered == [c for c in eng.concepts if is_mastered(c, res.root, cl)]
    assert "frac_add" not in res.mastered and "deriv_quotient" not in res.mastered
    assert "frac_equiv" in res.mastered
    assert res.blocking_term_ids == []  # no barrier -> no blocking words


def test_blocking_terms_from_class_wrong_think_right(fixture_content):
    eng = Engine(fixture_content, "entry_rectangle", "tr", "de", 3)
    eng.answer(Ask("area_rect_word_2", "class"), False)
    eng.answer(Ask("area_rect_word_2", "think"), True)
    eng.answer(Ask("area_rect_1", "class"), False)
    eng.answer(Ask("area_rect_1", "think"), True)
    res = eng.result()
    assert res.outcome == "language" and res.language_barrier
    # area_rect_word_2 terms (content order), then the entry's terms, de-duplicated
    assert res.blocking_term_ids == ["length", "width", "perimeter", "area"]


def test_fixture_is_valid_content(fixture_content):
    validate = pytest.importorskip("pipeline.validate")
    schema_path = BACKEND.parent / "content" / "schema.json"
    if not schema_path.exists():
        pytest.skip("content/schema.json not present in this checkout")
    schema = _load(schema_path)
    assert validate.validate_content(fixture_content, schema) == []
