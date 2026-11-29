"""Simulated learner and full diagnosis runs (docs/BUILD_PLAN.md 1.3).

A simulated learner answers from a *true* hypothesis (root concept or ``"none"``, language
barrier yes/no) using the engine's own likelihood table. Its RNG is
``mulberry32(seed + 1000003)`` with exactly one call per answered question:
``correct = rng() < P(correct | true hypothesis, action)``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from engine.engine import Ask, Engine, is_mastered, p_correct, prereq_closures
from engine.rng import mulberry32

LEARNER_SEED_OFFSET = 1000003


class SimulatedLearner:
    def __init__(
        self,
        content: dict[str, Any],
        root: str,
        lang_barrier: bool,
        seed: int,
        closures: dict[str, frozenset[str]] | None = None,
    ) -> None:
        self.root = root
        self.lang_barrier = lang_barrier
        self._rng = mulberry32(seed + LEARNER_SEED_OFFSET)
        self._closures = closures if closures is not None else prereq_closures(content)
        self._concept_of = {q["id"]: q["concept"] for q in content["questions"]}

    def p_correct(self, ask: Ask) -> float:
        mastered = is_mastered(self._concept_of[ask.question_id], self.root, self._closures)
        return p_correct(mastered, ask.lang, self.lang_barrier)

    def answer(self, ask: Ask) -> bool:
        return self._rng() < self.p_correct(ask)


def run_diagnosis(
    content: dict[str, Any],
    case: dict[str, Any],
    has_text: Callable[[str, str], bool] | None = None,
) -> dict[str, Any]:
    """Run one parity case end to end and return its trace (BUILD_PLAN 1.3 trace format).

    ``case`` = ``{"seed", "entry_id", "think_lang", "class_lang",
    "learner": {"root", "lang_barrier"}}`` (extra keys such as ``"id"`` are ignored).
    """
    seed = int(case["seed"])
    learner_spec = case["learner"]
    engine = Engine(
        content,
        case["entry_id"],
        case["think_lang"],
        case["class_lang"],
        seed,
        has_text=has_text,
        prior=case.get("prior"),
    )
    learner = SimulatedLearner(
        content, learner_spec["root"], bool(learner_spec["lang_barrier"]), seed
    )
    steps: list[dict[str, Any]] = []
    while (ask := engine.next()) is not None:
        correct = learner.answer(ask)
        engine.answer(ask, correct)
        top, top_p = engine.top()
        steps.append(
            {
                "i": len(steps),
                "question_id": ask.question_id,
                "lang": ask.lang,
                "correct": correct,
                "top": top,
                "top_p": top_p,
            }
        )
    result = engine.result()
    return {
        "seed": seed,
        "entry_id": case["entry_id"],
        "think_lang": case["think_lang"],
        "class_lang": case["class_lang"],
        "learner": {
            "root": learner_spec["root"],
            "lang_barrier": bool(learner_spec["lang_barrier"]),
        },
        "steps": steps,
        "result": {
            "outcome": result.outcome,
            "root": result.root,
            "language_barrier": result.language_barrier,
            "confidence": result.confidence,
            "questions_asked": result.questions_asked,
        },
    }
