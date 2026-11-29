"""Edurism reference diagnosis engine. Spec: docs/BUILD_PLAN.md 1.3, docs/DECISIONS.md E1-E7.

The TypeScript engine in ``frontend/src/engine/`` is a line-by-line port of this file and must
produce identical traces on the same content and seed (parity test: ``tests/test_parity.py``).
The engine is pure: no I/O, no clock, no global state. All randomness comes from ``mulberry32``.

Porting notes (TypeScript must mirror every point)
==================================================

Constants
    SLIP = 0.10, GUESS = 0.08, P_LANG = 0.30, STOP_CONFIDENCE = 0.90, MAX_QUESTIONS = 12,
    TIE_EPS = 1e-12. P(correct) values are the literals 0.08, 0.30 and 0.90 (``1 - SLIP`` is
    computed once as ``1.0 - 0.10``, which is exactly the double 0.9).

Concept set C and hypothesis order (all float sums run in this order)
    1. ``C`` = entry concept + all transitive prerequisites. ``C`` is listed in **the order of
       ``content.concepts``** (filter the array; never BFS/DFS order, never Set iteration order).
    2. Roots ``R`` = ``C`` in that order, then ``"none"`` last.
    3. Hypotheses are root-major: ``[r0|0, r0|1, r1|0, r1|1, ..., none|0, none|1]``.
       If ``think_lang == class_lang`` only the ``|0`` hypotheses exist:
       ``[r0|0, r1|0, ..., none|0]``.
    4. Prior: every hypothesis gets ``1.0 / n`` (one division, same value for all). With prior
       weights (``prior``: root concept id -> weight, default 1.0 for unlisted roots, both
       barrier bits share their root's weight): ``w[i] / total`` with ``total`` the plain
       left-to-right sum of ``w`` in hypothesis order starting from ``0.0``.
    ``posterior()`` returns a dict in exactly this order.

Mastery
    Concept ``c`` is NOT mastered under root ``r`` iff ``c == r`` or ``r`` is in the transitive
    prerequisite closure of ``c`` (closure over the whole content graph). Root ``"none"``:
    everything mastered. This is a boolean lookup; no floats involved.

Actions (BUILD_PLAN 1.3 "Actions", incl. the repair-exercise exclusion)
    Walk ``content.questions`` in array order. Skip a question if its concept is not in ``C`` or
    if its id appears in any ``repairs[].steps[].exercises`` (repair exercises stay fresh for the
    repair path). For each remaining question append ``(id, "class")`` only if
    ``has_text(id, class_lang)``, and then, only if ``think_lang != class_lang`` and
    ``has_text(id, think_lang)``, ``(id, "think")``.
    Default ``has_text(qid, lang)`` = ``question.text[lang]`` is a non-empty string (TS: same).
    ``has_text`` is called with ``class_lang`` first, then ``think_lang``, per question.
    This list order is "content order" for tie collection. Each action is asked at most once.

Likelihood of a correct answer for hypothesis h = (root, barrier) and action (q, lang)
    not mastered(concept(q))       -> 0.08
    mastered, lang == "class", barrier -> 0.30
    otherwise                       -> 0.90
    Precomputed per action as a vector in hypothesis order.

Bayes update (``answer``)
    ``w[i] = post[i] * L[i]`` if correct else ``post[i] * (1.0 - L[i])``; then
    ``total = sum(w)`` as a plain left-to-right loop starting from ``0.0``;
    then ``post[i] = w[i] / total`` (divide; do NOT multiply by ``1 / total``).

Entropy (bits)
    ``h = 0.0; for p in ps (hypothesis order): if p > 0: h -= p * log2(p)``.
    Use ``Math.log2`` (Python ``math.log2``). Zero/negative probabilities are skipped
    (log(0) guard).

Expected information gain of one action (``_eig``), all loops in hypothesis order
    ``p_c = 0.0; p_w = 0.0``
    ``for i: p_c += post[i] * L[i]; p_w += post[i] * (1.0 - L[i])``   (one loop, both sums)
    ``h_c = 0.0; if p_c > 0: for i: q = post[i] * L[i] / p_c; if q > 0: h_c -= q * log2(q)``
    ``h_w = 0.0; if p_w > 0: for i: q = post[i] * (1.0 - L[i]) / p_w; if q > 0: h_w -= q * log2(q)``
    (``1.0 - L[i]`` may be precomputed per action; it is the same double either way.)
    (``post[i] * L[i] / p_c`` is evaluated left to right: multiply first, then divide.)
    If ``p_c <= 0`` the correct branch contributes 0 (same for ``p_w``); this cannot happen with
    the constants above but keeps the code total.
    ``eig = h0 - (p_c * h_c + p_w * h_w)`` where ``h0`` = entropy of the current posterior.

Next action (``next``)
    0. ``answer()`` calls ``next()`` first when nothing is pending (TS rule 8), so replaying
       stored answers without calling ``next()`` consumes the RNG exactly like a live run.
    1. If a selected action is still pending (``next()`` called again before ``answer()``), return
       it again without touching the RNG. This makes ``next()`` idempotent (React StrictMode).
    2. If ``done()`` -> return ``None``/``null`` without calling the RNG.
    3. Compute ``eig`` for every unasked action in content order. ``best`` = running max with
       strict ``>`` starting from the first action's value.
    4. ``ties`` = unasked actions (content order) with ``eig >= best - 1e-12``.
    5. Call ``rng()`` **exactly once**, even if ``len(ties) == 1``:
       ``pick = ties[floor(r * len(ties))]``. So the RNG is consumed once per selected question.

Stop rule (``done``)
    ``top_p >= 0.90`` or ``len(history) >= 12`` or no unasked action left.

Top hypothesis
    Argmax over the posterior in hypothesis order with strict ``>``: the earliest hypothesis wins
    an exact tie.

Result (``result``)
    top = top hypothesis. ``root`` = top root, or ``None`` for ``"none"``.
    ``language_barrier`` = top barrier flag. ``confidence`` = top posterior.
    ``p_language_barrier`` = sum of the ``|1`` hypotheses' posteriors, left to right in
    hypothesis order, starting from ``0.0`` (``0.0`` when there are no ``|1`` hypotheses).
    ``outcome``: root != none -> "concept"; none + barrier -> "language"; else "none".
    Exception: no question was asked (no action at all, e.g. no question has text in the class
    language): ``outcome`` = "unknown", ``root`` None, ``language_barrier`` False,
    ``mastered`` and ``blocking_term_ids`` empty. The prior proves nothing, so nothing is
    claimed. ``confidence``/``p_language_barrier`` still report the (prior) posterior.
    ``mastered``: concepts of ``C`` (content order) that are mastered under the top hypothesis.
    ``blocking_term_ids``: empty unless ``language_barrier`` is true. Otherwise: walk
    ``content.questions`` in array order; if the question was answered wrong in "class" AND right
    in "think" during this diagnosis, append its ``key_terms[].id`` in order; then append the
    entry's ``key_terms[].id``. Duplicates keep their first position.

Seeds
    Engine RNG = ``mulberry32(seed)``; mulberry32 reduces its seed mod 2**32 (``seed >>> 0`` in TS,
    ``seed & 0xFFFFFFFF`` in Python). Seeds are non-negative integers below 2**53.

Learner simulator (``engine/simulate.py``)
    Learner RNG = ``mulberry32(seed + 1000003)``: add first (plain number), then mulberry32 reduces
    mod 2**32, so seed 4294967295 still matches (parity case c20). One ``rng()`` call per answered
    question, ``correct = r < P(correct | true hypothesis, action)`` (same likelihood table).

Trace (``engine/trace.py``, BUILD_PLAN 1.3 "Parity trace format")
    After each ``answer()``: ``{"i", "question_id", "lang", "correct", "top", "top_p"}`` where
    ``top``/``top_p`` are the top hypothesis after the update. ``result`` holds ``outcome``,
    ``root``, ``language_barrier``, ``confidence``, ``questions_asked``. Floats unrounded.
    The cases file's ``content`` path is relative to the repo root (or absolute); one
    ``<case id>.json`` per case.

Verified: an independent plain-JS port written from these notes reproduced all 20 parity cases
bit-exactly (max |top_p diff| 0.0) on the fixture and on content/content.json (2026-11-28).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from engine.rng import mulberry32

AskLang = Literal["class", "think"]
Outcome = Literal["concept", "language", "none", "unknown"]

SLIP = 0.10
GUESS = 0.08
P_LANG = 0.30
P_KNOWN = 1.0 - SLIP  # == 0.9 exactly as a double
STOP_CONFIDENCE = 0.90
MAX_QUESTIONS = 12
TIE_EPS = 1e-12
NONE_ROOT = "none"


@dataclass(frozen=True)
class Ask:
    question_id: str
    lang: AskLang


@dataclass(frozen=True)
class Answered:
    ask: Ask
    correct: bool


@dataclass(frozen=True)
class Diagnosis:
    outcome: Outcome
    root: str | None
    language_barrier: bool
    confidence: float
    p_language_barrier: float
    mastered: list[str] = field(default_factory=list)
    blocking_term_ids: list[str] = field(default_factory=list)
    questions_asked: int = 0


def hypothesis_id(root: str, barrier: bool) -> str:
    return f"{root}|{1 if barrier else 0}"


def prereq_closures(content: dict[str, Any]) -> dict[str, frozenset[str]]:
    """Transitive prerequisites of every concept (the concept itself excluded).

    Membership-only sets: their iteration order is never used for anything observable.
    """
    prereqs: dict[str, list[str]] = {
        c["id"]: list(c.get("prereqs", [])) for c in content["concepts"]
    }
    closures: dict[str, frozenset[str]] = {}
    for cid in prereqs:
        seen: set[str] = set()
        stack = list(prereqs[cid])
        while stack:
            p = stack.pop()
            if p in seen:
                continue
            if p not in prereqs:
                raise ValueError(f"concept {cid!r} has unknown prerequisite {p!r}")
            if p == cid:
                raise ValueError(f"prerequisite cycle through {cid!r}")
            seen.add(p)
            stack.extend(prereqs[p])
        closures[cid] = frozenset(seen)
    return closures


def is_mastered(concept: str, root: str, closures: dict[str, frozenset[str]]) -> bool:
    if root == NONE_ROOT:
        return True
    if concept == root:
        return False
    return root not in closures.get(concept, frozenset())


def p_correct(mastered: bool, lang: AskLang, barrier: bool) -> float:
    """Likelihood table of BUILD_PLAN 1.3."""
    if not mastered:
        return GUESS
    if lang == "class" and barrier:
        return P_LANG
    return P_KNOWN


def repair_exercise_ids(content: dict[str, Any]) -> frozenset[str]:
    ids: set[str] = set()
    for repair in content.get("repairs", []):
        for step in repair.get("steps", []):
            ids.update(step.get("exercises", []))
    return frozenset(ids)


def entropy(ps: Iterable[float]) -> float:
    h = 0.0
    for p in ps:
        if p > 0:
            h -= p * math.log2(p)
    return h


class Engine:
    """One diagnosis. API mirrors ``frontend/src/engine/types.ts`` in snake_case."""

    def __init__(
        self,
        content: dict[str, Any],
        entry_id: str,
        think_lang: str,
        class_lang: str,
        seed: int,
        has_text: Callable[[str, str], bool] | None = None,
        prior: Mapping[str, float] | None = None,
    ) -> None:
        entry = next((e for e in content["entries"] if e["id"] == entry_id), None)
        if entry is None:
            raise ValueError(f"unknown entry {entry_id!r}")
        closures = prereq_closures(content)
        entry_concept = entry["concept"]
        if entry_concept not in closures:
            raise ValueError(f"entry {entry_id!r} has unknown concept {entry_concept!r}")

        self._content = content
        self._entry = entry
        self._think_lang = think_lang
        self._class_lang = class_lang
        self._rng = mulberry32(seed)
        self._closures = closures

        in_c = closures[entry_concept] | {entry_concept}
        # C in content.concepts order (porting notes: never graph-walk order).
        self._concepts: list[str] = [c["id"] for c in content["concepts"] if c["id"] in in_c]
        roots = [*self._concepts, NONE_ROOT]
        barriers = [False] if think_lang == class_lang else [False, True]
        self._hyps: list[tuple[str, bool]] = [(r, b) for r in roots for b in barriers]
        self._hyp_ids: list[str] = [hypothesis_id(r, b) for r, b in self._hyps]
        n = len(self._hyps)
        if prior is None:
            uniform = 1.0 / n
            self._post: list[float] = [uniform] * n
        else:
            # Prior weights per root (intake's suspects); 1.0 for roots not listed. Normalised by
            # the left-to-right sum in hypothesis order (TS: same loop).
            weights = [float(prior.get(r, 1.0)) for r, _ in self._hyps]
            total = 0.0
            for w in weights:
                total += w
            self._post = [w / total for w in weights]

        if has_text is None:
            texts = {q["id"]: q.get("text", {}) for q in content["questions"]}

            def has_text(qid: str, lang: str) -> bool:
                value = texts.get(qid, {}).get(lang)
                return isinstance(value, str) and value != ""

        excluded = repair_exercise_ids(content)
        self._actions: list[Ask] = []
        self._lik: list[list[float]] = []  # P(correct | hypothesis), per action
        self._mis: list[list[float]] = []  # 1.0 - P(correct | hypothesis), per action
        self._concept_of: dict[str, str] = {}
        for q in content["questions"]:
            if q["concept"] not in in_c or q["id"] in excluded:
                continue
            self._concept_of[q["id"]] = q["concept"]
            langs: list[AskLang] = []
            if has_text(q["id"], class_lang):
                langs.append("class")
            if think_lang != class_lang and has_text(q["id"], think_lang):
                langs.append("think")
            for lang in langs:
                ask = Ask(q["id"], lang)
                self._actions.append(ask)
                lik = [
                    p_correct(is_mastered(q["concept"], r, closures), lang, b)
                    for r, b in self._hyps
                ]
                self._lik.append(lik)
                self._mis.append([1.0 - x for x in lik])
        self._index: dict[Ask, int] = {a: i for i, a in enumerate(self._actions)}
        self._asked: list[bool] = [False] * len(self._actions)
        self._history: list[Answered] = []
        self._pending: Ask | None = None

    # ---- read-only views -------------------------------------------------------------------

    @property
    def concepts(self) -> list[str]:
        """``C`` in content order."""
        return list(self._concepts)

    @property
    def hypotheses(self) -> list[str]:
        return list(self._hyp_ids)

    @property
    def actions(self) -> list[Ask]:
        """All diagnosis actions in content order (asked or not)."""
        return list(self._actions)

    def posterior(self) -> dict[str, float]:
        return dict(zip(self._hyp_ids, self._post, strict=True))

    def history(self) -> list[Answered]:
        return list(self._history)

    def top(self) -> tuple[str, float]:
        """Top hypothesis id and its probability (earliest wins an exact tie)."""
        ti = self._top_index()
        return self._hyp_ids[ti], self._post[ti]

    def _top_index(self) -> int:
        best_i = 0
        for i in range(1, len(self._post)):
            if self._post[i] > self._post[best_i]:
                best_i = i
        return best_i

    def done(self) -> bool:
        if self._post[self._top_index()] >= STOP_CONFIDENCE:
            return True
        if len(self._history) >= MAX_QUESTIONS:
            return True
        return not any(not asked for asked in self._asked)

    # ---- selection ---------------------------------------------------------------------------

    def _eig(self, lik: list[float], mis: list[float], h0: float) -> float:
        # mis[i] == 1.0 - lik[i] (precomputed once, same double). Loop order = hypothesis order.
        post = self._post
        log2 = math.log2
        p_c = 0.0
        p_w = 0.0
        for p, lc, lw in zip(post, lik, mis, strict=True):
            p_c += p * lc
            p_w += p * lw
        h_c = 0.0
        if p_c > 0:
            for p, lc in zip(post, lik, strict=True):
                q = p * lc / p_c
                if q > 0:
                    h_c -= q * log2(q)
        h_w = 0.0
        if p_w > 0:
            for p, lw in zip(post, mis, strict=True):
                q = p * lw / p_w
                if q > 0:
                    h_w -= q * log2(q)
        return h0 - (p_c * h_c + p_w * h_w)

    def information_gains(self) -> list[tuple[Ask, float]]:
        """EIG of every unasked action, content order. Pure (no RNG)."""
        h0 = entropy(self._post)
        return [
            (a, self._eig(self._lik[i], self._mis[i], h0))
            for i, a in enumerate(self._actions)
            if not self._asked[i]
        ]

    def next(self) -> Ask | None:
        if self._pending is not None:
            return self._pending
        if self.done():
            return None
        gains = self.information_gains()
        best = gains[0][1]
        for _, g in gains:
            if g > best:
                best = g
        ties = [a for a, g in gains if g >= best - TIE_EPS]
        r = self._rng()  # exactly one call per selection
        self._pending = ties[math.floor(r * len(ties))]
        return self._pending

    # ---- update ------------------------------------------------------------------------------

    def answer(self, ask: Ask, correct: bool) -> None:
        # Pick first when nothing is pending (porting notes, "Next action" 0 / TS rule 8): the
        # RNG is then consumed the same way whether or not the caller called next().
        if self._pending is None and self.next() is None:
            raise ValueError("diagnosis is already finished")
        idx = self._index.get(ask)
        if idx is None:
            raise ValueError(f"{ask} is not a diagnosis action")
        if self._asked[idx]:
            raise ValueError(f"{ask} was already answered")
        lik = self._lik[idx] if correct else self._mis[idx]
        post = self._post
        n = len(post)
        w = [post[i] * lik[i] for i in range(n)]
        total = 0.0
        for i in range(n):
            total += w[i]
        self._post = [w[i] / total for i in range(n)]
        self._asked[idx] = True
        self._history.append(Answered(ask, bool(correct)))
        self._pending = None

    # ---- result ------------------------------------------------------------------------------

    def result(self) -> Diagnosis:
        ti = self._top_index()
        root, barrier = self._hyps[ti]
        p_lang = 0.0
        for i, (_, b) in enumerate(self._hyps):
            if b:
                p_lang += self._post[i]
        if not self._history:
            # Nothing was asked: the prior proves nothing, so no diagnosis is claimed.
            return Diagnosis(
                outcome="unknown",
                root=None,
                language_barrier=False,
                confidence=self._post[ti],
                p_language_barrier=p_lang,
                mastered=[],
                blocking_term_ids=[],
                questions_asked=0,
            )
        mastered = [c for c in self._concepts if is_mastered(c, root, self._closures)]
        if root != NONE_ROOT:
            outcome: Outcome = "concept"
        elif barrier:
            outcome = "language"
        else:
            outcome = "none"
        return Diagnosis(
            outcome=outcome,
            root=None if root == NONE_ROOT else root,
            language_barrier=barrier,
            confidence=self._post[ti],
            p_language_barrier=p_lang,
            mastered=mastered,
            blocking_term_ids=self._blocking_terms() if barrier else [],
            questions_asked=len(self._history),
        )

    def _blocking_terms(self) -> list[str]:
        wrong_class: set[str] = set()
        right_think: set[str] = set()
        for h in self._history:
            if h.ask.lang == "class" and not h.correct:
                wrong_class.add(h.ask.question_id)
            elif h.ask.lang == "think" and h.correct:
                right_think.add(h.ask.question_id)
        ids: list[str] = []
        for q in self._content["questions"]:
            if q["id"] in wrong_class and q["id"] in right_think:
                for term in q.get("key_terms", []):
                    if term["id"] not in ids:
                        ids.append(term["id"])
        for term in self._entry.get("key_terms", []):
            if term["id"] not in ids:
                ids.append(term["id"])
        return ids
