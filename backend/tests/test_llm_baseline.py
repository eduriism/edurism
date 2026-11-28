"""LLM baseline (A7) tests: scripted StubBedrockClient policies, no network."""

import json
from pathlib import Path

import pytest

import benchmark.llm_baseline as lb
from benchmark.benchmark import run_benchmark, sample_learners
from benchmark.llm_baseline import (
    CACHE_POINT,
    MAX_QUESTIONS,
    BedrockMover,
    build_entry_context,
    paired,
    percentile,
    run_llm_baseline,
    run_llm_learner,
    summarize_llm,
    token_cost,
    validate_move,
    wilson,
)
from engine.engine import NONE_ROOT
from pipeline.bedrock import BedrockError, StubBedrockClient, client_error

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "engine_content.json").read_text(encoding="utf-8")
)
MODEL = "eu.anthropic.claude-haiku-5-5"
CANNOT_ASK = "You cannot ask more questions"


def no_sleep(_: float) -> None:
    pass


def ctx_for(entry_id: str):
    entry = next(e for e in FIXTURE["entries"] if e["id"] == entry_id)
    return build_entry_context(FIXTURE, entry, "en", entry["class_language"])


def case_for(entry_id: str, seed: int = 1):
    return next(c for c in sample_learners(FIXTURE, 20, seed) if c.entry_id == entry_id)


def prompt_of(request: dict) -> str:
    return request["messages"][0]["content"][0]["text"]


def mover_for(responder, **kw):
    client = StubBedrockClient(responder, input_tokens=kw.pop("input_tokens", 100))
    return client, BedrockMover(client, MODEL, sleep=no_sleep, **kw)


def ask_all_then(final: dict, ctx):
    """Policy: ask every action in a fixed order until told to stop, then answer `final`."""
    order = sorted(ctx.actions)
    state = {"i": 0}

    def respond(request):
        if CANNOT_ASK in prompt_of(request):
            return final
        qid, lang = order[state["i"]]
        state["i"] += 1
        return {"action": "ask", "question_id": qid, "lang": lang}

    return respond


# ----------------------------------------------------------------------------- the loop


def test_scripted_policy_drives_the_loop_and_request_shape():
    ctx = ctx_for("entry_rectangle")
    case = case_for("entry_rectangle")
    (q1, l1), (q2, l2) = sorted(ctx.actions)[:2]
    moves = iter(
        [
            {"action": "ask", "question_id": q1, "lang": l1, "reasoning": "start low"},
            {"action": "ask", "question_id": q2, "lang": l2},
            {"action": "final", "root": case.root, "language_barrier": case.lang_barrier},
        ]
    )
    client, mover = mover_for(lambda req: next(moves))
    rec = run_llm_learner(FIXTURE, ctx, case, mover)

    assert rec["questions_asked"] == 2 and len(rec["calls"]) == 3
    assert [(a["question_id"], a["lang"]) for a in rec["asks"]] == [(q1, l1), (q2, l2)]
    assert rec["root_ok"] and rec["lang_ok"] and rec["both_ok"]
    assert rec["invalid_moves"] == [] and not rec["forced_final"] and not rec["no_final"]
    assert rec["calls"][0]["input_tokens"] == 100

    # Static prefix identical on every turn, ending with the cache point; history only in user msg.
    systems = [req["system"] for req in client.calls]
    assert all(s == systems[0] for s in systems)
    assert systems[0] == [{"text": ctx.system}, CACHE_POINT]
    assert all(req["toolConfig"] == client.calls[0]["toolConfig"] for req in client.calls)
    req = client.calls[-1]
    assert req["inferenceConfig"] == {"maxTokens": 300}  # explicit; no temperature on Claude 5+
    assert req["toolConfig"]["toolChoice"] == {"tool": {"name": "diagnosis_move"}}
    assert "Questions asked so far: 2 of 12." in prompt_of(req)
    assert f"1. {q1}" in prompt_of(req) and f"2. {q2}" in prompt_of(req)
    # The learner's truth never reaches the model.
    assert "Questions asked so far: 0 of 12." in prompt_of(client.calls[0])


def test_learner_answers_come_from_the_simulated_learner():
    from engine.engine import Ask
    from engine.simulate import SimulatedLearner

    ctx = ctx_for("entry_derivative")
    case = case_for("entry_derivative")
    _, mover = mover_for(
        ask_all_then({"action": "final", "root": "none", "language_barrier": False}, ctx)
    )
    rec = run_llm_learner(FIXTURE, ctx, case, mover)
    twin = SimulatedLearner(FIXTURE, case.root, case.lang_barrier, case.seed)
    assert [a["correct"] for a in rec["asks"]] == [
        twin.answer(Ask(a["question_id"], a["lang"])) for a in rec["asks"]
    ]


def test_twelve_question_cap_forces_a_final():
    ctx = ctx_for("entry_derivative")
    assert len(ctx.actions) > MAX_QUESTIONS
    case = case_for("entry_derivative")
    final = {"action": "final", "root": case.root, "language_barrier": not case.lang_barrier}
    client, mover = mover_for(ask_all_then(final, ctx))
    rec = run_llm_learner(FIXTURE, ctx, case, mover)
    assert rec["questions_asked"] == MAX_QUESTIONS
    assert len(rec["calls"]) == MAX_QUESTIONS + 1
    assert CANNOT_ASK in prompt_of(client.calls[-1])
    assert rec["root_ok"] and not rec["lang_ok"] and not rec["both_ok"]


def test_asking_after_the_cap_is_invalid_and_no_final_scores_wrong():
    ctx = ctx_for("entry_rectangle")  # 18 actions
    case = case_for("entry_rectangle")
    order = sorted(ctx.actions)
    state = {"i": 0}

    def respond(request):  # never gives a final answer
        qid, lang = order[state["i"] % len(order)]
        state["i"] += 1
        return {"action": "ask", "question_id": qid, "lang": lang}

    _, mover = mover_for(respond)
    rec = run_llm_learner(FIXTURE, ctx, case, mover)
    assert rec["questions_asked"] == MAX_QUESTIONS
    assert len(rec["calls"]) == MAX_QUESTIONS + 2  # final asked, corrected once, then given up
    assert len(rec["invalid_moves"]) == 2 and rec["no_final"]
    assert rec["prediction"] is None
    assert not (rec["root_ok"] or rec["lang_ok"] or rec["both_ok"])


def test_one_invalid_move_gets_a_corrective_reask():
    ctx = ctx_for("entry_rectangle")
    case = case_for("entry_rectangle")
    qid, lang = sorted(ctx.actions)[0]
    moves = iter(
        [
            {"action": "ask", "question_id": "no_such_q", "lang": "class"},
            {"action": "ask", "question_id": qid, "lang": lang},
            {"action": "final", "root": NONE_ROOT, "language_barrier": False},
        ]
    )
    client, mover = mover_for(lambda req: next(moves))
    rec = run_llm_learner(FIXTURE, ctx, case, mover)
    assert rec["invalid_moves"] == ["unknown question_id 'no_such_q'"]
    assert not rec["forced_final"] and rec["questions_asked"] == 1
    assert "Your previous reply was invalid: unknown question_id" in prompt_of(client.calls[1])
    assert "invalid" not in prompt_of(client.calls[2])


def test_second_invalid_move_forces_a_final_answer():
    ctx = ctx_for("entry_rectangle")
    case = case_for("entry_rectangle")
    qid, lang = sorted(ctx.actions)[0]
    moves = iter(
        [
            {"action": "ask", "question_id": qid, "lang": lang},
            {"action": "ask", "question_id": qid, "lang": lang},  # already asked
            {"action": "final", "root": "made_up", "language_barrier": False},  # unknown root
            {"action": "final", "root": case.root, "language_barrier": case.lang_barrier},
        ]
    )
    client, mover = mover_for(lambda req: next(moves))
    rec = run_llm_learner(FIXTURE, ctx, case, mover)
    assert rec["forced_final"] and not rec["no_final"]
    assert len(rec["invalid_moves"]) == 2 and rec["questions_asked"] == 1
    assert CANNOT_ASK in prompt_of(client.calls[3])
    assert rec["both_ok"]


def test_reply_without_tool_call_counts_as_invalid_and_keeps_tokens():
    ctx = ctx_for("entry_rectangle")
    case = case_for("entry_rectangle")
    replies = iter(["text", {"action": "final", "root": "none", "language_barrier": False}])

    class Client:
        calls: list = []

        def converse(self, **request):
            self.calls.append(request)
            r = next(replies)
            usage = {"inputTokens": 7, "outputTokens": 3, "cacheReadInputTokens": 5}
            if r == "text":
                return {
                    "output": {"message": {"content": [{"text": "I think..."}]}},
                    "stopReason": "end_turn",
                    "usage": usage,
                }
            return StubBedrockClient(lambda _: r).converse(**request)

    rec = run_llm_learner(FIXTURE, ctx, case, BedrockMover(Client(), MODEL, sleep=no_sleep))
    assert len(rec["invalid_moves"]) == 1 and "no valid diagnosis_move" in rec["invalid_moves"][0]
    assert rec["calls"][0]["error"] and rec["calls"][0]["input_tokens"] == 7
    assert rec["calls"][0]["cache_read_tokens"] == 5
    assert rec["prediction"] == {"root": "none", "language_barrier": False}


def test_validate_move_rules():
    ctx = ctx_for("entry_rectangle")
    qid = sorted(ctx.question_ids)[0]
    ok = {"action": "ask", "question_id": qid, "lang": "think"}
    assert validate_move(ctx, ok, set(), False) == (
        {"action": "ask", "question_id": qid, "lang": "think"},
        None,
    )
    assert validate_move(ctx, ok, {(qid, "think")}, False)[1].startswith("question")
    assert validate_move(ctx, {**ok, "lang": "class"}, {(qid, "think")}, False)[1] is None
    assert "no more questions" in validate_move(ctx, ok, set(), True)[1]
    assert "lang must be" in validate_move(ctx, {**ok, "lang": "de"}, set(), False)[1]
    assert "action must be" in validate_move(ctx, {"action": "guess"}, set(), False)[1]
    assert "not a JSON object" in validate_move(ctx, [1], set(), False)[1]
    fin = {"action": "final", "root": NONE_ROOT, "language_barrier": True}
    assert validate_move(ctx, fin, set(), True)[1] is None
    assert "unknown root" in validate_move(ctx, {**fin, "root": "frac_add"}, set(), True)[1]
    assert "true or false" in validate_move(ctx, {**fin, "language_barrier": "yes"}, set(), True)[1]


def test_think_version_missing_is_invalid():
    entry = next(e for e in FIXTURE["entries"] if e["id"] == "entry_rectangle")
    ctx = build_entry_context(FIXTURE, entry, "xx", entry["class_language"])  # no "xx" texts
    qid = sorted(ctx.question_ids)[0]
    move = {"action": "ask", "question_id": qid, "lang": "think"}
    assert "has no think version" in validate_move(ctx, move, set(), False)[1]
    assert "think version: yes" not in ctx.system


# ----------------------------------------------------------------------------- Bedrock layer


def test_throttling_is_retried_by_converse_structured():
    state = {"n": 0}

    def respond(request):
        state["n"] += 1
        if state["n"] == 1:
            return client_error("ThrottlingException", 429)
        return {"action": "final", "root": "none", "language_barrier": False}

    slept = []
    client = StubBedrockClient(respond)
    mover = BedrockMover(client, MODEL, sleep=slept.append)
    data, rec = mover("sys", "prompt")
    assert data["action"] == "final" and rec.attempts == 2 and len(slept) == 1


def test_unsupported_cache_point_falls_back_without_it():
    def respond(request):
        if CACHE_POINT in request.get("system", []):
            return client_error("ValidationException")  # message mentions nothing about caching
        return {"action": "final", "root": "none", "language_barrier": False}

    mover = BedrockMover(StubBedrockClient(respond), MODEL, sleep=no_sleep)
    with pytest.raises(BedrockError):  # unrelated validation errors are not swallowed
        mover("sys", "prompt")

    def respond_cache(request):
        if CACHE_POINT in request.get("system", []):
            exc = client_error("ValidationException")
            exc.response["Error"]["Message"] = "prompt caching is not supported"
            exc.args = ("prompt caching is not supported",)
            return exc
        return {"action": "final", "root": "none", "language_barrier": False}

    client = StubBedrockClient(respond_cache)
    mover = BedrockMover(client, MODEL, sleep=no_sleep)
    data, _ = mover("sys", "prompt")
    assert data["action"] == "final" and mover.cache is False
    assert client.calls[-1]["system"] == [{"text": "sys"}]


# ----------------------------------------------------------------------------- run + resume


def oracle_policy(request):
    """Asks nothing and answers 'none' with no barrier (cheap, deterministic)."""
    return {"action": "final", "root": NONE_ROOT, "language_barrier": False}


def test_run_uses_the_engine_benchmark_learners(tmp_path):
    client, mover = mover_for(oracle_policy)
    report = run_llm_baseline(
        FIXTURE,
        n=12,
        seed=5,
        mover=mover,
        model_id=MODEL,
        jsonl_path=tmp_path / "r.jsonl",
        concurrency=3,
        log=lambda s: None,
    )
    assert report["complete"] and report["completed"] == 12 and len(client.calls) == 12
    lines = (tmp_path / "r.jsonl").read_text(encoding="utf-8").splitlines()
    recs = sorted((json.loads(x) for x in lines), key=lambda r: r["index"])
    assert [r["case"] for r in recs] == [
        {
            "index": c.index,
            "entry_id": c.entry_id,
            "think_lang": c.think_lang,
            "class_lang": c.class_lang,
            "root": c.root,
            "lang_barrier": c.lang_barrier,
            "seed": c.seed,
        }
        for c in sample_learners(FIXTURE, 12, 5)
    ]
    # The engine row is the engine benchmark on exactly these learners.
    eng = report["engine_same_learners"]
    assert {k: eng[k] for k in ("n", "accuracy", "questions_asked", "outcomes")} == {
        k: run_benchmark(FIXTURE, n=12, seed=5)["overall"][k]
        for k in ("n", "accuracy", "questions_asked", "outcomes")
    }
    assert eng["llm_calls"] == 0
    # Oracle 'none/no barrier' is right exactly for the learners whose truth is none/no barrier.
    truth = [(r["case"]["root"], r["case"]["lang_barrier"]) for r in recs]
    assert report["llm"]["accuracy"]["both"]["k"] == truth.count((NONE_ROOT, False))
    assert report["llm"]["llm_calls"]["total"] == 12


def test_resume_skips_finished_learners(tmp_path):
    path = tmp_path / "r.jsonl"
    _, mover = mover_for(oracle_policy)
    first = run_llm_baseline(
        FIXTURE, n=6, seed=2, mover=mover, model_id=MODEL, jsonl_path=path, log=lambda s: None
    )

    def boom(system, prompt):
        raise AssertionError("no call expected on a full resume")

    again = run_llm_baseline(
        FIXTURE, n=6, seed=2, mover=boom, model_id=MODEL, jsonl_path=path, log=lambda s: None
    )
    assert again["resumed_from_jsonl"] == 6 and again["llm"] == first["llm"]

    # Crash simulation: keep 4 records plus a half-written line; only 2 learners run again.
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(lines[:4]) + "\n" + lines[4][:30], encoding="utf-8")
    client, mover = mover_for(oracle_policy)
    resumed = run_llm_baseline(
        FIXTURE, n=6, seed=2, mover=mover, model_id=MODEL, jsonl_path=path, log=lambda s: None
    )
    assert resumed["resumed_from_jsonl"] == 4 and len(client.calls) == 2
    assert resumed["complete"] and resumed["llm"]["accuracy"] == first["llm"]["accuracy"]

    # A different model (or prompt/content) never reuses the records.
    client, mover = mover_for(oracle_policy)
    other = run_llm_baseline(
        FIXTURE, n=6, seed=2, mover=mover, model_id="other", jsonl_path=path, log=lambda s: None
    )
    assert other["resumed_from_jsonl"] == 0 and len(client.calls) == 6


def test_failed_learners_are_reported_not_scored(tmp_path):
    def respond(request):
        if "rectangle" in request["system"][0]["text"]:
            return client_error("AccessDeniedException", 403)
        return {"action": "final", "root": NONE_ROOT, "language_barrier": False}

    _, mover = mover_for(respond)
    report = run_llm_baseline(
        FIXTURE,
        n=4,
        seed=1,
        mover=mover,
        model_id=MODEL,
        jsonl_path=tmp_path / "r.jsonl",
        log=lambda s: None,
    )
    assert not report["complete"] and report["completed"] == 2
    assert [f["index"] for f in report["failed"]] == [1, 3]
    assert report["llm"]["n"] == 2 and report["engine_same_learners"]["n"] == 2


# ----------------------------------------------------------------------------- metrics


def test_percentile_nearest_rank():
    assert percentile([], 50) is None
    assert percentile([5], 95) == 5
    assert percentile([4, 1, 3, 2], 50) == 2
    assert percentile(range(1, 21), 95) == 19
    assert percentile(range(1, 101), 95) == 95
    assert percentile([1, 2, 3], 100) == 3


def test_wilson_interval():
    assert wilson(0, 0) is None
    lo, hi = wilson(18, 20)
    assert lo == pytest.approx(0.699, abs=1e-3) and hi == pytest.approx(0.9721, abs=1e-3)
    assert wilson(20, 20)[1] == 1.0 and wilson(0, 20)[0] == 0.0


def test_token_cost_and_summary_math():
    price = {"input": 0.11, "output": 0.55, "cache_read": 0.011, "cache_write": 0.1375}
    tokens = {"input": 1_000_000, "output": 2_000_000, "cache_read": 0, "cache_write": 1_000_000}
    assert token_cost(tokens, price) == pytest.approx(0.11 + 1.10 + 0.1375)
    assert token_cost(tokens, None) is None

    def call(i, o, lat, err=None, cr=0, cw=0, att=1):
        return {
            "input_tokens": i,
            "output_tokens": o,
            "cache_read_tokens": cr,
            "cache_write_tokens": cw,
            "latency_ms": lat,
            "wall_ms": lat + 10,
            "attempts": att,
            "error": err,
        }

    records = [
        {
            "root_ok": True,
            "lang_ok": True,
            "both_ok": True,
            "questions_asked": 2,
            "prediction": {"root": "a", "language_barrier": False},
            "calls": [call(100, 10, 200, cw=50), call(100, 10, 300, cr=50), call(100, 10, 400)],
            "invalid_moves": [],
            "forced_final": False,
            "no_final": False,
            "wall_ms": 1000,
        },
        {
            "root_ok": False,
            "lang_ok": True,
            "both_ok": False,
            "questions_asked": 0,
            "prediction": None,
            "calls": [call(50, 5, 100, err="x", att=3)],
            "invalid_moves": ["x", "y"],
            "forced_final": True,
            "no_final": True,
            "wall_ms": 3000,
        },
    ]
    s = summarize_llm(records, price)
    assert s["n"] == 2
    assert s["accuracy"]["root"]["value"] == 0.5 and s["accuracy"]["lang"]["value"] == 1.0
    assert s["questions_asked"] == {"mean": 1.0, "median": 1.0, "max": 2}
    assert s["llm_calls"] == {
        "total": 4,
        "per_diagnosis_mean": 2.0,
        "per_diagnosis_max": 3,
        "retried_attempts": 2,
    }
    assert {k: s["tokens"][k] for k in ("input", "output", "cache_read", "cache_write")} == {
        "input": 350,
        "output": 35,
        "cache_read": 50,
        "cache_write": 50,
    }
    assert s["latency_ms"]["call_p50"] == 200 and s["latency_ms"]["call_p95"] == 400
    assert s["latency_ms"]["diagnosis_wall_sum"] == 4000
    assert s["invalid_moves"] == {
        "total": 2,
        "learners_with_any": 1,
        "forced_finals": 1,
        "no_final": 1,
        "structured_output_errors": 1,
    }
    expected = (350 * 0.11 + 35 * 0.55 + 50 * 0.011 + 50 * 0.1375) / 1e6
    assert s["cost_usd"]["total"] == round(expected, 6)
    assert s["outcomes"] == {"concept": 1, "no_final": 1}
    assert summarize_llm(records, None)["cost_usd"] == {"total": "n/a", "per_diagnosis": "n/a"}

    pb = paired([{"both_ok": True}, {"both_ok": False}], records)
    assert pb == {
        "engine_ok__llm_ok": 1,
        "engine_ok__llm_wrong": 0,
        "engine_wrong__llm_ok": 0,
        "engine_wrong__llm_wrong": 1,
    }


def test_prices_have_source_and_date():
    for model, p in lb.PRICES.items():
        assert model.startswith("eu.")
        for k in ("input", "output", "cache_read", "cache_write"):
            assert isinstance(p[k], float) and p[k] > 0
        assert p["source"].startswith("https://") and p["checked"]


# ----------------------------------------------------------------------------- CLI


def test_cli_writes_report_and_comparison(tmp_path, monkeypatch):
    fixture_path = Path(__file__).parent / "fixtures" / "engine_content.json"
    stub = StubBedrockClient(oracle_policy)
    monkeypatch.setattr(lb, "get_client", lambda region, profile: stub)
    engine_ref = tmp_path / "engine.json"
    engine_ref.write_text(
        json.dumps({"overall": run_benchmark(FIXTURE, n=40, seed=1)["overall"]}),
        encoding="utf-8",
    )
    code = lb.main(
        [
            "--content",
            str(fixture_path),
            "--n",
            "4",
            "--seed",
            "1",
            "--model-id",
            MODEL,
            "--region",
            "eu-west-1",
            "--out-dir",
            str(tmp_path),
            "--engine-ref",
            str(engine_ref),
        ]
    )
    assert code == 0
    data = json.loads((tmp_path / "baseline_eu-anthropic-claude-haiku-5-5.json").read_text("utf-8"))
    assert data["complete"] and data["region"] == "eu-west-1" and data["llm"]["n"] == 4
    assert data["price"] == lb.PRICES[MODEL]
    md = (tmp_path / "comparison.md").read_text(encoding="utf-8")
    assert "simulated learners test the search, not the teaching" in md.lower()
    assert "Engine reference (n=40)" in md and "| Both correct |" in md
    assert (tmp_path / "baseline_eu-anthropic-claude-haiku-5-5.jsonl").exists()
