"""LLM baseline (BUILD_PLAN A7): an LLM acting as the diagnoser, on the engine's simulated learners.

    python -m benchmark.llm_baseline --n 20 --seed 1 --model-id eu.anthropic.claude-haiku-5-5 \\
        --region eu-west-1 --profile edurism --concurrency 2

Fairness rules (docs/BUILD_PLAN.md A7: report the numbers as they come out, never tune the
prompt to lose):

* Same learners: ``benchmark.benchmark.sample_learners`` (identical draws to the engine
  benchmark); the learner answers through ``SimulatedLearner.answer(Ask)``, so the LLM only ever
  learns correct/incorrect, exactly like the engine.
* Same information: the concept graph of the entry (ids, names, prerequisites), the engine's
  candidate questions for the entry (id, concept, English text, whether a think-language version
  exists), the class/think languages, the answer-noise model the engine uses (slip/guess/language
  numbers) and the history of (question, language, correct/incorrect).
* Same budget: at most 12 questions, each (question, language) at most once.

Each turn is one Bedrock Converse call with a forced tool; the reply is
``{"action":"ask","question_id","lang"}`` or ``{"action":"final","root","language_barrier"}``.
An invalid move gets one corrective re-ask; a second invalid move is counted and forces a final
answer (no valid final at all scores as wrong). The static prefix (tool + system prompt with the
concept graph and question bank) is identical on every turn of an entry and ends with a Bedrock
prompt cache point; only the user message (history) changes.

Per-learner records are appended to ``results/baseline_<model-slug>.jsonl``; a rerun skips the
learners already there (resume after a crash or throttling). The report is written to
``results/baseline_<model-slug>.json`` and ``results/comparison.md``.

Simulated learners test the search, not the teaching (docs/DECISIONS.md).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from benchmark.benchmark import (
    DEFAULT_CONTENT,
    LearnerCase,
    _summary,
    entry_setups,
    sample_learners,
    score_engine,
)
from engine.engine import (
    GUESS,
    MAX_QUESTIONS,
    NONE_ROOT,
    P_KNOWN,
    P_LANG,
    STOP_CONFIDENCE,
    Ask,
    Engine,
    prereq_closures,
)
from engine.simulate import SimulatedLearner
from pipeline.bedrock import (
    BedrockError,
    StructuredOutputError,
    converse_structured,
    get_client,
    resolve_model_id,
    resolve_region,
)

RESULTS_DIR = Path(__file__).resolve().parent / "results"
PROMPT_VERSION = "a7-v1"
DEFAULT_MAX_TOKENS = 300
TOOL_NAME = "diagnosis_move"
CACHE_POINT = {"cachePoint": {"type": "default"}}

# Prices in USD per 1M tokens. Only verified numbers go here; a model without an entry reports
# cost "n/a". Checked 2026-11-28 in the official AWS Price List bulk file for Amazon Bedrock
# foundation models, region eu-west-1 (publicationDate 2026-11-23T09:58:41Z). The "eu." model id
# is a geographic (EU) cross-region inference profile, billed at the "Standard" (non-Global)
# rows; long-context rows (> 200k tokens) do not apply. Cache write = 5-minute TTL.
PRICES: dict[str, dict[str, Any]] = {
    "eu.anthropic.claude-haiku-5-5": {
        "currency": "USD",
        "unit": "per 1M tokens",
        "input": 0.11,
        "output": 0.55,
        "cache_read": 0.011,
        "cache_write": 0.1375,
        "tier": "Standard (EU geographic inference profile, non-Global, <=200k context); "
        "cache write = 5-minute TTL",
        "source": "https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/"
        "AmazonBedrockFoundationModels/current/eu-west-1/index.json (Claude Haiku 5.5, usage "
        "types EU-MP:EU_input_tokens_standard, EU_output_tokens_standard, "
        "EU_cache_read_tokens_standard, EU_cache_write_tokens_standard; "
        "publicationDate 2026-11-23T09:58:41Z)",
        "checked": "2026-11-28",
    },
}

LANG_NAMES = {"en": "English", "de": "German", "tr": "Turkish", "es": "Spanish"}

MOVE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "reasoning": {
            "type": "string",
            "description": "Optional, at most 25 words: why this move.",
        },
        "action": {"type": "string", "enum": ["ask", "final"]},
        "question_id": {"type": "string", "description": "For action=ask: a question id."},
        "lang": {
            "type": "string",
            "enum": ["class", "think"],
            "description": "For action=ask: ask in the class language or the think language.",
        },
        "root": {
            "type": "string",
            "description": 'For action=final: a concept id from the graph, or "none".',
        },
        "language_barrier": {"type": "boolean", "description": "For action=final."},
    },
    "required": ["action"],
}
TOOL_DESCRIPTION = (
    "Make your move: ask one diagnostic question, or give the final diagnosis. "
    'Ask: {"action":"ask","question_id":"...","lang":"class"|"think"}. '
    'Final: {"action":"final","root":"<concept id or none>","language_barrier":true|false}.'
)


# ----------------------------------------------------------------------------- entry context


@dataclass(frozen=True)
class EntryContext:
    """Everything static for one entry: the LLM's view and the move validator's tables."""

    entry_id: str
    think_lang: str
    class_lang: str
    concepts: tuple[str, ...]  # C, content order
    actions: frozenset[tuple[str, str]]  # (question_id, lang), as in the engine
    question_ids: frozenset[str]
    system: str
    system_sha: str

    @property
    def roots(self) -> frozenset[str]:
        return frozenset((*self.concepts, NONE_ROOT))


def _lang_name(code: str) -> str:
    return f"{LANG_NAMES.get(code, code)} ({code})"


def _en(text: dict[str, str]) -> str:
    return text.get("en") or next(iter(text.values()), "")


def build_entry_context(
    content: dict[str, Any], entry: dict[str, Any], think_lang: str, class_lang: str
) -> EntryContext:
    eng = Engine(content, entry["id"], think_lang, class_lang, 0)
    concepts = eng.concepts
    actions = eng.actions
    question_ids = list(dict.fromkeys(a.question_id for a in actions))
    has_think = {a.question_id for a in actions if a.lang == "think"}
    by_id = {c["id"]: c for c in content["concepts"]}
    questions = {q["id"]: q for q in content["questions"]}

    graph = []
    for cid in concepts:
        c = by_id[cid]
        prereqs = ", ".join(c.get("prereqs", [])) or "none"
        graph.append(f"- {cid}: {_en(c.get('name', {})) or cid}; prerequisites: {prereqs}")
    bank = []
    for qid in question_ids:
        q = questions[qid]
        think = "yes" if qid in has_think else "no"
        bank.append(f"- {qid} | {q['concept']} | think version: {think} | {_en(q['text'])}")

    p_known, p_guess, p_lang = round(P_KNOWN * 100), round(GUESS * 100), round(P_LANG * 100)
    system = f"""You are diagnosing why a learner failed a maths exercise. You choose diagnostic \
questions one at a time, see whether each answer was correct, and then give a final diagnosis.

THE LEARNER
- The class is taught in {_lang_name(class_lang)}: this is the "class" language.
- The learner thinks in {_lang_name(think_lang)}: this is the "think" language.
- The learner failed this exercise (concept {entry["concept"]}): {_en(entry["text"])}

WHAT YOU MUST FIND
1. root: the deepest missing prerequisite, i.e. the one concept the learner never mastered, or \
"none" if every concept in the graph is mastered. If the root is concept R, then R and every \
concept that depends on R (directly or through other concepts) are NOT mastered; all other \
concepts are mastered.
2. language_barrier: true if the learner struggles with the class language itself (they know \
the maths but fail questions posed in the class language), otherwise false. The root and the \
language barrier are independent: a learner can have both, one or neither.

HOW ANSWERS BEHAVE (answers are noisy: slips and lucky guesses happen)
- A question on a mastered concept is answered correctly about {p_known}% of the time.
- A question on a concept that is not mastered is answered correctly about {p_guess}% of the \
time.
- With a language barrier, a question on a mastered concept asked in the class language is \
answered correctly only about {p_lang}% of the time; asked in the think language it is still \
about {p_known}%.
- You only learn whether each answer was correct or incorrect.

RULES
- Ask at most {MAX_QUESTIONS} questions. Stop asking once you are confident (about \
{round(STOP_CONFIDENCE * 100)}% sure); accuracy matters most.
- Each question can be asked at most once per language: once in "class" and, only if it has a \
think version, once in "think".
- Use only question ids from the question bank, and only concept ids from the concept graph \
(or "none") as the root.
- Reply only by calling the tool {TOOL_NAME}.

CONCEPT GRAPH (id: English name; prerequisites)
{chr(10).join(graph)}

QUESTION BANK (id | concept | think version available | English text)
{chr(10).join(bank)}
"""
    return EntryContext(
        entry_id=entry["id"],
        think_lang=think_lang,
        class_lang=class_lang,
        concepts=tuple(concepts),
        actions=frozenset((a.question_id, a.lang) for a in actions),
        question_ids=frozenset(question_ids),
        system=system,
        system_sha=hashlib.sha256(system.encode("utf-8")).hexdigest()[:16],
    )


def turn_prompt(
    history: list[dict[str, Any]], must_final: bool, correction: str | None = None
) -> str:
    lines = [f"Questions asked so far: {len(history)} of {MAX_QUESTIONS}."]
    if history:
        for i, h in enumerate(history, 1):
            verdict = "correct" if h["correct"] else "incorrect"
            lines.append(
                f"{i}. {h['question_id']} (concept {h['concept']}), {h['lang']} language: {verdict}"
            )
    else:
        lines.append("(none yet)")
    lines.append("")
    if must_final:
        lines.append(
            'You cannot ask more questions. Give your final diagnosis now (action "final").'
        )
    else:
        lines.append("Make your next move: ask one question or give your final diagnosis.")
    if correction:
        lines.append(
            f"Your previous reply was invalid: {correction}. Reply again with a valid move."
        )
    return "\n".join(lines)


def validate_move(
    ctx: EntryContext, data: Any, asked: set[tuple[str, str]], must_final: bool
) -> tuple[dict[str, Any] | None, str | None]:
    """``(normalized move, None)`` or ``(None, reason)``."""
    if not isinstance(data, dict):
        return None, "the reply is not a JSON object"
    action = data.get("action")
    if action == "ask":
        if must_final:
            return None, 'no more questions are allowed; use action "final"'
        qid, lang = data.get("question_id"), data.get("lang")
        if not isinstance(qid, str) or qid not in ctx.question_ids:
            return None, f"unknown question_id {qid!r}"
        if lang not in ("class", "think"):
            return None, f'lang must be "class" or "think", got {lang!r}'
        if (qid, lang) not in ctx.actions:
            return None, f"question {qid} has no think version"
        if (qid, lang) in asked:
            return None, f"question {qid} was already asked in the {lang} language"
        return {"action": "ask", "question_id": qid, "lang": lang}, None
    if action == "final":
        root, barrier = data.get("root"), data.get("language_barrier")
        if not isinstance(root, str) or root not in ctx.roots:
            return None, f'unknown root {root!r} (use a concept id from the graph or "none")'
        if not isinstance(barrier, bool):
            return None, "language_barrier must be true or false"
        return {"action": "final", "root": root, "language_barrier": barrier}, None
    return None, f'action must be "ask" or "final", got {action!r}'


# ----------------------------------------------------------------------------- the LLM call


@dataclass
class CallRecord:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    latency_ms: int = 0  # Bedrock metrics.latencyMs
    wall_ms: int = 0  # client round trip of the successful attempt
    attempts: int = 1
    error: str | None = None  # the model answered, but not with a usable tool call


class _RecordingClient:
    """Wraps a bedrock-runtime client: adds the cache point and keeps the raw usage/timing."""

    def __init__(self, inner: Any, cache_point: bool) -> None:
        self.inner = inner
        self.cache_point = cache_point
        self.raw_usage: dict[str, Any] = {}
        self.wall_ms = 0

    def converse(self, **request: Any) -> dict:
        if self.cache_point and request.get("system"):
            request = {**request, "system": [*request["system"], CACHE_POINT]}
        t0 = time.perf_counter()
        response = self.inner.converse(**request)
        self.wall_ms = int((time.perf_counter() - t0) * 1000)
        self.raw_usage = dict(response.get("usage", {}))
        return response


Mover = Callable[[str, str], tuple[Any, CallRecord]]


class BedrockMover:
    """One diagnosis move per call: ``mover(system, prompt) -> (tool input | None, CallRecord)``.

    Retries (throttling, 5xx, transport) are ``converse_structured``'s. A reply without a usable
    tool call returns ``(None, record)`` with ``record.error`` set (counted as an invalid move).
    Other Bedrock errors propagate. Thread-safe: no per-call state is shared.
    """

    def __init__(
        self,
        client: Any,
        model_id: str,
        *,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        cache: bool = True,
        max_attempts: int = 8,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.client = client
        self.model_id = model_id
        self.max_tokens = max_tokens
        self.cache = cache
        self.max_attempts = max_attempts
        self.sleep = sleep

    def __call__(self, system: str, prompt: str) -> tuple[Any, CallRecord]:
        while True:
            rec_client = _RecordingClient(self.client, self.cache)
            try:
                data, usage = converse_structured(
                    prompt,
                    MOVE_SCHEMA,
                    tool_name=TOOL_NAME,
                    system=system,
                    client=rec_client,
                    model_id=self.model_id,
                    tool_description=TOOL_DESCRIPTION,
                    max_tokens=self.max_tokens,
                    max_attempts=self.max_attempts,
                    max_delay=30.0,
                    sleep=self.sleep,
                )
                return data, self._record(rec_client, usage)
            except StructuredOutputError as exc:
                rec = self._record(rec_client, exc.usage)
                rec.error = str(exc)
                return None, rec
            except BedrockError as exc:
                if self.cache and exc.code == "ValidationException" and "cach" in str(exc).lower():
                    self.cache = False  # model without prompt caching: retry without the point
                    continue
                raise

    @staticmethod
    def _record(rec_client: _RecordingClient, usage: Any) -> CallRecord:
        raw = rec_client.raw_usage
        return CallRecord(
            input_tokens=int(raw.get("inputTokens", 0)),
            output_tokens=int(raw.get("outputTokens", 0)),
            cache_read_tokens=int(raw.get("cacheReadInputTokens", 0) or 0),
            cache_write_tokens=int(raw.get("cacheWriteInputTokens", 0) or 0),
            latency_ms=int(usage.latency_ms) if usage is not None else 0,
            wall_ms=rec_client.wall_ms,
            attempts=int(usage.attempts) if usage is not None else 1,
        )


# ----------------------------------------------------------------------------- one learner


def run_key(case: LearnerCase, ctx: EntryContext, model_id: str, max_tokens: int) -> str:
    """Identity of one learner record; a rerun with the same key is skipped (resume)."""
    return "|".join(
        str(x)
        for x in (
            PROMPT_VERSION,
            model_id,
            max_tokens,
            ctx.system_sha,
            case.index,
            case.entry_id,
            case.think_lang,
            case.class_lang,
            case.root,
            int(case.lang_barrier),
            case.seed,
        )
    )


def run_llm_learner(
    content: dict[str, Any],
    ctx: EntryContext,
    case: LearnerCase,
    mover: Mover,
    closures: dict[str, frozenset[str]] | None = None,
) -> dict[str, Any]:
    """One diagnosis by the LLM; returns the scored record (JSON-serialisable)."""
    t0 = time.perf_counter()
    learner = SimulatedLearner(content, case.root, case.lang_barrier, case.seed, closures=closures)
    concept_of = {q["id"]: q["concept"] for q in content["questions"]}
    history: list[dict[str, Any]] = []
    asked: set[tuple[str, str]] = set()
    calls: list[CallRecord] = []
    invalid: list[str] = []
    forced_final = False
    final: dict[str, Any] | None = None

    while final is None:
        must_final = forced_final or len(history) >= MAX_QUESTIONS or len(asked) >= len(ctx.actions)
        correction: str | None = None
        move: dict[str, Any] | None = None
        for _ in range(2):  # one corrective re-ask
            data, rec = mover(ctx.system, turn_prompt(history, must_final, correction))
            calls.append(rec)
            if rec.error is not None:
                move, err = None, f"no valid {TOOL_NAME} tool call ({rec.error})"
            else:
                move, err = validate_move(ctx, data, asked, must_final)
            if move is not None:
                break
            invalid.append(str(err))
            correction = err
        if move is None:
            if must_final:
                break  # no valid final answer at all: scored as wrong
            forced_final = True
            continue
        if move["action"] == "final":
            final = move
            break
        ask = Ask(move["question_id"], move["lang"])
        correct = learner.answer(ask)
        asked.add((ask.question_id, ask.lang))
        history.append(
            {
                "question_id": ask.question_id,
                "concept": concept_of[ask.question_id],
                "lang": ask.lang,
                "correct": correct,
            }
        )

    root_ok = final is not None and final["root"] == case.root
    lang_ok = final is not None and final["language_barrier"] == case.lang_barrier
    return {
        "index": case.index,
        "case": asdict(case),
        "prediction": (
            None
            if final is None
            else {"root": final["root"], "language_barrier": final["language_barrier"]}
        ),
        "root_ok": root_ok,
        "lang_ok": lang_ok,
        "both_ok": root_ok and lang_ok,
        "questions_asked": len(history),
        "asks": [{k: h[k] for k in ("question_id", "lang", "correct")} for h in history],
        "invalid_moves": invalid,
        "forced_final": forced_final,
        "no_final": final is None,
        "calls": [asdict(c) for c in calls],
        "wall_ms": int((time.perf_counter() - t0) * 1000),
    }


# ----------------------------------------------------------------------------- metrics


def percentile(values: Iterable[float], q: float) -> float | None:
    """Nearest-rank percentile (q in 0..100); None for no values."""
    v = sorted(values)
    if not v:
        return None
    rank = max(1, math.ceil(q / 100 * len(v)))
    return v[min(rank, len(v)) - 1]


def wilson(k: int, n: int, z: float = 1.96) -> list[float] | None:
    """95% Wilson score interval for k successes out of n."""
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(max(0.0, mid - half), 4), round(min(1.0, mid + half), 4)]


def token_cost(tokens: dict[str, int], price: dict[str, Any] | None) -> float | None:
    if price is None:
        return None
    return (
        tokens["input"] * price["input"]
        + tokens["output"] * price["output"]
        + tokens["cache_read"] * price["cache_read"]
        + tokens["cache_write"] * price["cache_write"]
    ) / 1_000_000


def summarize_llm(records: list[dict[str, Any]], price: dict[str, Any] | None) -> dict[str, Any]:
    n = len(records)
    calls = [c for r in records for c in r["calls"]]
    qs = [r["questions_asked"] for r in records]
    per_diag_calls = [len(r["calls"]) for r in records]
    tokens = {
        "input": sum(c["input_tokens"] for c in calls),
        "output": sum(c["output_tokens"] for c in calls),
        "cache_read": sum(c["cache_read_tokens"] for c in calls),
        "cache_write": sum(c["cache_write_tokens"] for c in calls),
    }
    cost = token_cost(tokens, price)

    def acc(key: str) -> dict[str, Any]:
        k = sum(1 for r in records if r[key])
        return {"value": round(k / n, 4) if n else None, "k": k, "ci95": wilson(k, n)}

    outcomes = Counter(
        "no_final"
        if r["prediction"] is None
        else (
            "concept"
            if r["prediction"]["root"] != NONE_ROOT
            else ("language" if r["prediction"]["language_barrier"] else "none")
        )
        for r in records
    )
    return {
        "n": n,
        "accuracy": {"root": acc("root_ok"), "lang": acc("lang_ok"), "both": acc("both_ok")},
        "questions_asked": {
            "mean": round(statistics.fmean(qs), 3) if qs else None,
            "median": statistics.median(qs) if qs else None,
            "max": max(qs) if qs else None,
        },
        "llm_calls": {
            "total": len(calls),
            "per_diagnosis_mean": round(statistics.fmean(per_diag_calls), 3) if n else None,
            "per_diagnosis_max": max(per_diag_calls) if n else None,
            "retried_attempts": sum(c["attempts"] - 1 for c in calls),
        },
        "tokens": {
            **tokens,
            "per_diagnosis_mean": {k: round(v / n, 1) for k, v in tokens.items()} if n else None,
        },
        "latency_ms": {
            "call_p50": percentile([c["latency_ms"] for c in calls], 50),
            "call_p95": percentile([c["latency_ms"] for c in calls], 95),
            "call_wall_p50": percentile([c["wall_ms"] for c in calls], 50),
            "call_wall_p95": percentile([c["wall_ms"] for c in calls], 95),
            "diagnosis_wall_p50": percentile([r["wall_ms"] for r in records], 50),
            "diagnosis_wall_p95": percentile([r["wall_ms"] for r in records], 95),
            "diagnosis_wall_sum": sum(r["wall_ms"] for r in records),
        },
        "invalid_moves": {
            "total": sum(len(r["invalid_moves"]) for r in records),
            "learners_with_any": sum(1 for r in records if r["invalid_moves"]),
            "forced_finals": sum(1 for r in records if r["forced_final"]),
            "no_final": sum(1 for r in records if r["no_final"]),
            "structured_output_errors": sum(1 for c in calls if c["error"]),
        },
        "cost_usd": {
            "total": round(cost, 6) if cost is not None else "n/a",
            "per_diagnosis": round(cost / n, 6) if cost is not None and n else "n/a",
        },
        "outcomes": dict(sorted(outcomes.items())),
    }


def paired(engine_rows: list[dict[str, Any]], llm_records: list[dict[str, Any]]) -> dict[str, int]:
    """Per-learner agreement on "both correct" (same learners, same order)."""
    out = Counter()
    for e, m in zip(engine_rows, llm_records, strict=True):
        out[
            ("engine_ok" if e["both_ok"] else "engine_wrong")
            + "__"
            + ("llm_ok" if m["both_ok"] else "llm_wrong")
        ] += 1
    return {
        k: out.get(k, 0)
        for k in (
            "engine_ok__llm_ok",
            "engine_ok__llm_wrong",
            "engine_wrong__llm_ok",
            "engine_wrong__llm_wrong",
        )
    }


# ----------------------------------------------------------------------------- the run


def model_slug(model_id: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", model_id.lower()).strip("-")


def load_jsonl(path: Path) -> dict[str, dict[str, Any]]:
    done: dict[str, dict[str, Any]] = {}
    if not path.exists():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue  # a line cut by a crash; that learner is simply rerun
        if isinstance(rec, dict) and "key" in rec:
            done[rec["key"]] = rec
    return done


def run_llm_baseline(
    content: dict[str, Any],
    *,
    n: int,
    seed: int,
    mover: Mover,
    model_id: str,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    jsonl_path: Path,
    concurrency: int = 2,
    think_lang: str | None = None,
    price: dict[str, Any] | None = None,
    log: Callable[[str], None] = lambda s: print(s, file=sys.stderr, flush=True),
) -> dict[str, Any]:
    t0 = time.perf_counter()
    closures = prereq_closures(content)
    ctxs = {
        e["id"]: build_entry_context(content, e, think, e["class_language"])
        for e, think, _ in entry_setups(content, think_lang)
    }
    cases = list(sample_learners(content, n, seed, think_lang))
    keys = {c.index: run_key(c, ctxs[c.entry_id], model_id, max_tokens) for c in cases}

    done = load_jsonl(jsonl_path)
    todo = [c for c in cases if keys[c.index] not in done]
    resumed = n - len(todo)
    if resumed:
        log(f"resuming: {resumed} of {n} learners already in {jsonl_path.name}")

    lock = threading.Lock()
    failures: list[dict[str, Any]] = []
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)

    def work(case: LearnerCase) -> dict[str, Any]:
        rec = run_llm_learner(content, ctxs[case.entry_id], case, mover, closures)
        return {"key": keys[case.index], "model_id": model_id, **rec}

    with ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
        futures = {pool.submit(work, c): c for c in todo}
        for fut in as_completed(futures):
            case = futures[fut]
            try:
                rec = fut.result()
            except Exception as exc:  # recorded; the learner is retried on resume
                failures.append({"index": case.index, "error": f"{type(exc).__name__}: {exc}"})
                log(f"learner {case.index} FAILED: {type(exc).__name__}: {exc}")
                continue
            with lock:
                with jsonl_path.open("a", encoding="utf-8", newline="\n") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                done[rec["key"]] = rec
                finished = sum(1 for c in cases if keys[c.index] in done)
            pred = rec["prediction"]
            log(
                f"[{finished}/{n}] learner {case.index} {case.entry_id} true={case.root}/"
                f"{int(case.lang_barrier)} got={pred['root'] if pred else None}/"
                f"{int(pred['language_barrier']) if pred else '-'} both_ok={rec['both_ok']} "
                f"q={rec['questions_asked']} calls={len(rec['calls'])} "
                f"invalid={len(rec['invalid_moves'])}"
            )

    complete = [c for c in cases if keys[c.index] in done]
    records = [done[keys[c.index]] for c in complete]
    e0 = time.perf_counter()
    engine_rows = [score_engine(content, c, closures) for c in complete]
    engine_ms = (time.perf_counter() - e0) * 1000

    return {
        "params": {
            "n": n,
            "seed": seed,
            "model_id": model_id,
            "max_tokens": max_tokens,
            "prompt_version": PROMPT_VERSION,
            "concurrency": concurrency,
            "entries": [
                {
                    "entry_id": c.entry_id,
                    "think_lang": c.think_lang,
                    "class_lang": c.class_lang,
                    "roots": len(c.roots),
                    "actions": len(c.actions),
                    "system_sha256_16": c.system_sha,
                }
                for c in ctxs.values()
            ],
            "sampling": "benchmark.benchmark.sample_learners (identical to the engine "
            "benchmark: entry round-robin; root uniform over C+none; barrier p=0.5; "
            "rng=mulberry32(seed))",
        },
        "complete": len(records) == n,
        "completed": len(records),
        "failed": sorted(failures, key=lambda f: f["index"]),
        "resumed_from_jsonl": resumed,
        "run_wall_s": round(time.perf_counter() - t0, 1),
        "price": price,
        "llm": summarize_llm(records, price),
        "engine_same_learners": {
            **_summary(engine_rows),
            "llm_calls": 0,
            "python_ms_per_diagnosis": round(engine_ms / len(engine_rows), 2)
            if engine_rows
            else None,
        },
        "paired_both_ok": paired(engine_rows, records),
        "by_entry": {
            eid: {
                "llm": summarize_llm([r for r in records if r["case"]["entry_id"] == eid], price),
                "engine": _summary([r for r in engine_rows if r["entry_id"] == eid]),
            }
            for eid in ctxs
        },
    }


# ----------------------------------------------------------------------------- comparison.md


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x * 100:.1f}%"


def _ci(acc: dict[str, Any]) -> str:
    ci = acc.get("ci95")
    return f"{_pct(acc['value'])} [{_pct(ci[0])}, {_pct(ci[1])}]" if ci else _pct(acc["value"])


def render_comparison(report: dict[str, Any], engine_ref: dict[str, Any] | None) -> str:
    p, llm, eng = report["params"], report["llm"], report["engine_same_learners"]
    n = llm["n"]
    ref = engine_ref["overall"] if engine_ref else None
    model = p["model_id"]

    def eng_acc(key: str) -> str:
        k = round(eng["accuracy"][key] * eng["n"]) if eng["accuracy"][key] is not None else 0
        return _ci({"value": eng["accuracy"][key], "ci95": wilson(k, eng["n"])})

    rows = [
        ("Root concept correct", eng_acc("root"), _ci(llm["accuracy"]["root"])),
        ("Language barrier correct", eng_acc("lang"), _ci(llm["accuracy"]["lang"])),
        ("Both correct", eng_acc("both"), _ci(llm["accuracy"]["both"])),
        (
            "Questions asked (mean / median / max)",
            "{mean} / {median} / {max}".format(**eng["questions_asked"]),
            "{mean} / {median} / {max}".format(**llm["questions_asked"]),
        ),
        (
            "LLM calls per diagnosis (mean / max)",
            "0",
            f"{llm['llm_calls']['per_diagnosis_mean']} / {llm['llm_calls']['per_diagnosis_max']}",
        ),
        (
            "Tokens per diagnosis (input / output / cache read / cache write)",
            "0",
            "{input} / {output} / {cache_read} / {cache_write}".format(
                **(
                    llm["tokens"]["per_diagnosis_mean"]
                    or dict.fromkeys(("input", "output", "cache_read", "cache_write"), "n/a")
                )
            ),
        ),
        (
            "Latency per LLM call (Bedrock p50 / p95)",
            "none",
            f"{llm['latency_ms']['call_p50']} ms / {llm['latency_ms']['call_p95']} ms",
        ),
        (
            "Wall time per diagnosis (p50 / p95)",
            f"{eng['python_ms_per_diagnosis']} ms compute (Python, this laptop)",
            f"{_s(llm['latency_ms']['diagnosis_wall_p50'])} / "
            f"{_s(llm['latency_ms']['diagnosis_wall_p95'])}",
        ),
        (
            "Invalid moves (total / learners affected / no valid final)",
            "0 (cannot happen)",
            f"{llm['invalid_moves']['total']} / {llm['invalid_moves']['learners_with_any']} / "
            f"{llm['invalid_moves']['no_final']}",
        ),
        (
            "Cost per diagnosis",
            "USD 0 (no model calls)",
            "n/a"
            if llm["cost_usd"]["per_diagnosis"] == "n/a"
            else f"USD {llm['cost_usd']['per_diagnosis']:.6f}",
        ),
    ]
    ref_col = {
        "Root concept correct": _pct(ref["accuracy"]["root"]) if ref else "n/a",
        "Language barrier correct": _pct(ref["accuracy"]["lang"]) if ref else "n/a",
        "Both correct": _pct(ref["accuracy"]["both"]) if ref else "n/a",
        "Questions asked (mean / median / max)": (
            "{mean} / {median} / {max}".format(**ref["questions_asked"]) if ref else "n/a"
        ),
    }
    pb = report["paired_both_ok"]
    price = report.get("price")
    lines = [
        "# Diagnosis benchmark: Edurism engine vs an LLM diagnoser",
        "",
        "> Simulated learners test the search, not the teaching.",
        "",
        f"Generated by `python -m benchmark.llm_baseline` (prompt `{p['prompt_version']}`). "
        f"LLM: `{model}` on Amazon Bedrock, maxTokens {p['max_tokens']}. "
        f"Same {n} simulated learners for both columns (seed {p['seed']}); "
        f"run {'complete' if report['complete'] else 'INCOMPLETE'}. "
        f"Content pack: version {report.get('content_version') or 'n/a'}"
        + (
            f"; engine reference on content version {engine_ref.get('content_version')}"
            if engine_ref and engine_ref.get("content_version")
            else ""
        )
        + ".",
        "",
        f"| Metric | Edurism engine (same {n} learners) | LLM diagnoser (same {n} learners) "
        f"| Engine reference (n={ref['n'] if ref else 'n/a'}) |",
        "|---|---|---|---|",
    ]
    for name, e, m in rows:
        lines.append(f"| {name} | {e} | {m} | {ref_col.get(name, '')} |")
    lines += [
        "",
        "Accuracy cells show the 95% Wilson interval in brackets: with n="
        f"{n} the intervals are wide, so treat small gaps as noise.",
        "",
        f"Per learner (both correct): engine and LLM both right {pb['engine_ok__llm_ok']}, "
        f"only the engine right {pb['engine_ok__llm_wrong']}, only the LLM right "
        f"{pb['engine_wrong__llm_ok']}, both wrong {pb['engine_wrong__llm_wrong']}.",
        "",
        f"Totals for the LLM run: {llm['llm_calls']['total']} calls, tokens input "
        f"{llm['tokens']['input']}, output {llm['tokens']['output']}, cache read "
        f"{llm['tokens']['cache_read']}, cache write {llm['tokens']['cache_write']}; "
        f"retried attempts {llm['llm_calls']['retried_attempts']}; total cost "
        + ("n/a" if llm["cost_usd"]["total"] == "n/a" else f"USD {llm['cost_usd']['total']:.4f}")
        + ".",
        "",
        "## Method",
        "",
        "- **Learners:** `benchmark.benchmark.sample_learners`, the same draws as the engine "
        "benchmark (entry round-robin, root uniform over the entry's concepts + none, language "
        "barrier p=0.5). Each learner answers through `SimulatedLearner.answer`, which uses the "
        "engine's own likelihood table (slip 0.10, guess 0.08, class language with a barrier "
        "0.30). Both diagnosers only see correct/incorrect.",
        "- **The LLM sees what the engine sees:** the entry's concept graph (ids, names, "
        "prerequisites), the engine's candidate questions (id, concept, English text, whether a "
        "think-language version exists), the two languages, the answer-noise numbers above and "
        "the full answer history. It must find the root (or none) and the language barrier, with "
        "at most 12 questions, each (question, language) at most once, and is told to stop at "
        "about 90% confidence (the engine's stop rule).",
        "- **One move per call:** forced tool call returning ask or final. An invalid move gets "
        "one corrective re-ask; a second invalid move forces a final answer; no valid final "
        "scores as wrong. No extended thinking; an optional 25-word `reasoning` field is allowed "
        "before the move.",
        "- **Prompt caching:** the tool + system prompt (graph + question bank) are identical on "
        "every turn of an entry and end with a Bedrock cache point; cache read/write tokens are "
        "reported as Bedrock returns them (input tokens exclude cached tokens).",
        "- **Engine column:** our Python reference engine (identical to the browser TS engine by "
        "the parity test) on exactly the same learners. Its time is pure compute on this "
        "laptop; it makes no network call.",
        "- **Latency:** Bedrock `metrics.latencyMs` per call; diagnosis wall time is the sum of "
        f"the client round trips of one learner (concurrency {p['concurrency']}).",
    ]
    if price:
        lines.append(
            f"- **Prices** ({price['currency']} {price['unit']}, checked {price['checked']}): "
            f"input {price['input']}, output {price['output']}, cache read "
            f"{price['cache_read']}, cache write {price['cache_write']}; {price['tier']}. "
            f"Source: {price['source']}."
        )
    else:
        lines.append("- **Prices:** no verified price for this model, so cost is n/a.")
    lines += [
        "",
        "## Limitations",
        "",
        "- Simulated learners test the search, not the teaching: they follow the engine's own "
        "answer model exactly, which is the engine's home ground. Real learners are messier.",
        f"- n={n} is small (cost and time); the engine reference row uses n="
        f"{ref['n'] if ref else 'n/a'} on the same sampler.",
        "- One model, one prompt, temperature not settable on this model generation; no "
        "prompt tuning in either direction. Other models or agent designs may do better or "
        "worse.",
        "- Content is the current `content/content.json`; results change if the question bank "
        "changes.",
        "",
    ]
    return "\n".join(lines)


def _s(ms: float | None) -> str:
    return "n/a" if ms is None else f"{ms / 1000:.1f} s"


# ----------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="LLM-as-diagnoser baseline on simulated learners.")
    ap.add_argument("--content", default=str(DEFAULT_CONTENT))
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--think-lang", default=None)
    ap.add_argument("--model-id", default=None, help="default: $BEDROCK_MODEL_ID")
    ap.add_argument("--region", default=None, help="default: $AWS_REGION or eu-central-1")
    ap.add_argument("--profile", default=None)
    ap.add_argument("--concurrency", type=int, default=2)
    ap.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    ap.add_argument("--max-attempts", type=int, default=8, help="Bedrock retries per call")
    ap.add_argument("--no-cache", action="store_true", help="no prompt cache point")
    ap.add_argument("--out-dir", default=str(RESULTS_DIR))
    ap.add_argument(
        "--engine-ref", default=str(RESULTS_DIR / "engine.json"), help="n=500 engine results"
    )
    args = ap.parse_args(argv)

    model_id = resolve_model_id(args.model_id)
    region = resolve_region(args.region)
    content = json.loads(Path(args.content).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    slug = model_slug(model_id)
    price = PRICES.get(model_id)
    mover = BedrockMover(
        get_client(region, args.profile),
        model_id,
        max_tokens=args.max_tokens,
        cache=not args.no_cache,
        max_attempts=args.max_attempts,
    )
    report = run_llm_baseline(
        content,
        n=args.n,
        seed=args.seed,
        mover=mover,
        model_id=model_id,
        max_tokens=args.max_tokens,
        jsonl_path=out_dir / f"baseline_{slug}.jsonl",
        concurrency=args.concurrency,
        think_lang=args.think_lang,
        price=price,
    )
    report = {
        "label": "LLM baseline. Simulated learners test the search, not the teaching.",
        "region": region,
        "prompt_cache_point": mover.cache,
        "content_version": content.get("version"),
        **report,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    out_json = out_dir / f"baseline_{slug}.json"
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    ref_path = Path(args.engine_ref)
    engine_ref = json.loads(ref_path.read_text(encoding="utf-8")) if ref_path.exists() else None
    (out_dir / "comparison.md").write_text(
        render_comparison(report, engine_ref), encoding="utf-8", newline="\n"
    )
    llm, eng = report["llm"], report["engine_same_learners"]
    print(
        f"{llm['n']}/{args.n} learners | LLM both {llm['accuracy']['both']['value']} "
        f"(root {llm['accuracy']['root']['value']}, lang {llm['accuracy']['lang']['value']}), "
        f"q mean {llm['questions_asked']['mean']}, calls {llm['llm_calls']['total']}, "
        f"tokens in {llm['tokens']['input']} out {llm['tokens']['output']} cache r/w "
        f"{llm['tokens']['cache_read']}/{llm['tokens']['cache_write']}, cost "
        f"{llm['cost_usd']['total']} | engine both {eng['accuracy']['both']} | -> {out_json}"
    )
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
