"""Engine benchmark: N simulated learners, deterministic.

    python -m benchmark.benchmark --content ../content/content.json --n 500 --seed 1

Simulated learners test the search, not the teaching (docs/DECISIONS.md, pitch claims).

Sampling (all from ``mulberry32(--seed)``, so a run is reproducible): learner ``k`` uses entry
``entries[k % len(entries)]`` (content order), then draws, in this order, its root uniformly from
that entry's roots (``C`` in content order + ``"none"``), its language barrier (``rng() < 0.5``;
always ``False`` when think == class) and its engine seed ``floor(rng() * 2**31)``. The think
language per entry is ``--think-lang`` or, by default, the first language of the entry's text that
is not its class language. The class language is the entry's ``class_language``.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from engine.engine import (
    GUESS,
    MAX_QUESTIONS,
    NONE_ROOT,
    P_KNOWN,
    P_LANG,
    SLIP,
    STOP_CONFIDENCE,
    TIE_EPS,
    Engine,
    prereq_closures,
)
from engine.rng import mulberry32
from engine.simulate import LEARNER_SEED_OFFSET, SimulatedLearner

BACKEND = Path(__file__).resolve().parents[1]
DEFAULT_CONTENT = BACKEND.parent / "content" / "content.json"
DEFAULT_OUT = Path(__file__).resolve().parent / "results" / "engine.json"


def default_think_lang(entry: dict[str, Any]) -> str:
    for lang in entry["text"]:
        if lang != entry["class_language"]:
            return lang
    return entry["class_language"]


def _acc(rows: list[dict[str, Any]], key: str) -> float | None:
    return round(sum(r[key] for r in rows) / len(rows), 4) if rows else None


def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    qs = [r["questions_asked"] for r in rows]
    return {
        "n": len(rows),
        "accuracy": {
            "root": _acc(rows, "root_ok"),
            "lang": _acc(rows, "lang_ok"),
            "both": _acc(rows, "both_ok"),
        },
        "questions_asked": {
            "mean": round(statistics.fmean(qs), 3) if qs else None,
            "median": statistics.median(qs) if qs else None,
            "max": max(qs) if qs else None,
        },
        "stopped_by_confidence": _acc(rows, "confident"),
        "outcomes": dict(sorted(Counter(r["outcome"] for r in rows).items())),
    }


@dataclass(frozen=True)
class LearnerCase:
    """One simulated learner of the benchmark (the same draws for the engine and the LLM)."""

    index: int
    entry_id: str
    think_lang: str
    class_lang: str
    root: str
    lang_barrier: bool
    seed: int


EntrySetup = tuple[dict[str, Any], str, list[str]]


def entry_setups(content: dict[str, Any], think_lang: str | None = None) -> list[EntrySetup]:
    """``(entry, think language, roots = C + "none")`` per entry, in content order."""
    setups: list[EntrySetup] = []
    for entry in content["entries"]:
        think = think_lang or default_think_lang(entry)
        probe = Engine(content, entry["id"], think, entry["class_language"], 0)
        setups.append((entry, think, [*probe.concepts, NONE_ROOT]))
    return setups


def sample_learners(
    content: dict[str, Any], n: int, seed: int = 1, think_lang: str | None = None
) -> Iterator[LearnerCase]:
    """The benchmark's learners, in order (sampling rules in the module docstring)."""
    rng = mulberry32(seed)
    setups = entry_setups(content, think_lang)
    for k in range(n):
        entry, think, roots = setups[k % len(setups)]
        cls = entry["class_language"]
        root = roots[math.floor(rng() * len(roots))]
        barrier = rng() < 0.5
        if think == cls:
            barrier = False
        eseed = math.floor(rng() * 2**31)
        yield LearnerCase(k, entry["id"], think, cls, root, barrier, eseed)


def score_engine(
    content: dict[str, Any],
    case: LearnerCase,
    closures: dict[str, frozenset[str]] | None = None,
) -> dict[str, Any]:
    """Run our engine on one learner and score it against the learner's true hypothesis."""
    eng = Engine(content, case.entry_id, case.think_lang, case.class_lang, case.seed)
    learner = SimulatedLearner(content, case.root, case.lang_barrier, case.seed, closures=closures)
    while (ask := eng.next()) is not None:
        eng.answer(ask, learner.answer(ask))
    res = eng.result()
    got_root = res.root if res.root is not None else NONE_ROOT
    return {
        "entry_id": case.entry_id,
        "root_ok": got_root == case.root,
        "lang_ok": res.language_barrier == case.lang_barrier,
        "both_ok": got_root == case.root and res.language_barrier == case.lang_barrier,
        "questions_asked": res.questions_asked,
        "outcome": res.outcome,
        "confident": res.confidence >= STOP_CONFIDENCE,
        "root": got_root,
        "language_barrier": res.language_barrier,
    }


def run_benchmark(
    content: dict[str, Any], n: int = 500, seed: int = 1, think_lang: str | None = None
) -> dict[str, Any]:
    closures = prereq_closures(content)
    setups = entry_setups(content, think_lang)
    rows = [
        score_engine(content, case, closures)
        for case in sample_learners(content, n, seed, think_lang)
    ]

    return {
        "params": {
            "n": n,
            "seed": seed,
            "entries": [
                {
                    "entry_id": e["id"],
                    "think_lang": t,
                    "class_lang": e["class_language"],
                    "roots": len(r),
                }
                for e, t, r in setups
            ],
            "engine": {
                "slip": SLIP,
                "guess": GUESS,
                "p_lang": P_LANG,
                "p_known": P_KNOWN,
                "stop_confidence": STOP_CONFIDENCE,
                "max_questions": MAX_QUESTIONS,
                "tie_eps": TIE_EPS,
                "learner_seed_offset": LEARNER_SEED_OFFSET,
            },
            "sampling": "entry round-robin; root uniform over C+none; barrier p=0.5 "
            "(none if think==class); engine seed floor(rng()*2^31); rng=mulberry32(seed)",
        },
        "overall": _summary(rows),
        "by_entry": {
            e["id"]: _summary([r for r in rows if r["entry_id"] == e["id"]]) for e, _, _ in setups
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Benchmark the Edurism engine on simulated learners.")
    ap.add_argument("--content", default=str(DEFAULT_CONTENT), help="content.json path")
    ap.add_argument("--n", type=int, default=500, help="number of simulated learners")
    ap.add_argument("--seed", type=int, default=1, help="sampling seed")
    ap.add_argument("--think-lang", default=None, help="override the think language")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output JSON path")
    ap.add_argument("--label", default=None, help="free-text label stored in the output")
    args = ap.parse_args(argv)

    content_path = Path(args.content).resolve()
    content = json.loads(content_path.read_text(encoding="utf-8"))
    t0 = time.perf_counter()
    report = run_benchmark(content, n=args.n, seed=args.seed, think_lang=args.think_lang)
    elapsed = time.perf_counter() - t0
    try:
        shown_path = content_path.relative_to(BACKEND.parent).as_posix()
    except ValueError:
        shown_path = content_path.name
    out = {
        "label": args.label or "Simulated learners test the search, not the teaching.",
        "content_path": shown_path,
        "content_version": content.get("version"),
        "content_counts": {
            k: len(content.get(k, [])) for k in ("concepts", "questions", "entries")
        },
        **report,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n")
    o = out["overall"]
    print(
        f"{o['n']} learners in {elapsed:.1f}s | accuracy root {o['accuracy']['root']} "
        f"lang {o['accuracy']['lang']} both {o['accuracy']['both']} | questions mean "
        f"{o['questions_asked']['mean']} median {o['questions_asked']['median']} max "
        f"{o['questions_asked']['max']} | outcomes {o['outcomes']} -> {out_path}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
