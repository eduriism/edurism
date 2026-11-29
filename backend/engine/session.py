"""Session content: the small content pack one diagnosis runs on (data contract v3).

``frontend/src/content/session.ts`` is a line-by-line port; both must build the same JSON
(parity test: ``tests/test_parity.py``). Pure: no I/O.

Given the graph (content/graph.json), the bank questions of the concepts involved and a start
concept, ``session_content`` returns a v2-shaped content dict the engine runs on unchanged:

1. **Covered** concepts have at least ``graph["min_questions"]`` questions (the graph's
   ``questions`` count, so a client needs the bank files of the selected concepts only).
2. **Ancestors by distance.** Breadth-first search from the start over ``prereqs`` (in their
   listed order); every concept gets its shortest distance and a discovery index.
3. **Selection** (at most ``max_concepts``, start included): whole distance levels of *covered*
   ancestors are added while they fit. At the first level that doesn't fit, its covered
   concepts are ranked by how many selected concepts have them as a transitive prerequisite
   (more first), then by discovery index, and the best ones fill the remaining places.
   Uncovered concepts are never selected, but the search walks through them.
4. **Session prerequisites.** For each selected concept: the nearest selected concepts reached
   through ``prereqs`` (walking through unselected ones), deduplicated in first-seen order.
5. **Order and layers.** ``layer`` = longest path from a root inside the session graph;
   concepts are listed by (layer, selection index).
6. **Questions.** The entry question is the start concept's bank question at
   ``seed % len(questions)``. Every concept then contributes its first ``per_concept`` bank
   questions (bank order), the entry question excluded.
7. **Entry.** ``id = "entry__" + question id``, the question's text, answer and key terms,
   ``persona = "learner"``, ``class_language`` as given.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping, Sequence
from typing import Any

ENTRY_PREFIX = "entry__"
MAX_CONCEPTS = 12
PER_CONCEPT = 6
#: Prior weight of a suspect root (intake), relative to 1 for every other root.
SUSPECT_WEIGHT = 3.0


def entry_id_for(question_id: str) -> str:
    return ENTRY_PREFIX + question_id


def _source(graph: Mapping[str, Any], source_id: str | None) -> dict[str, Any] | None:
    for s in graph.get("sources", []):
        if s["id"] == source_id:
            out = {"name": s["name"], "license": s["license"]}
            if s.get("url"):
                out["url"] = s["url"]
            return out
    return None


def select_concepts(
    graph: Mapping[str, Any], start: str, max_concepts: int = MAX_CONCEPTS
) -> list[str]:
    """Selected concept ids in selection order (start first). Rules 1-3."""
    concepts = {c["id"]: c for c in graph["concepts"]}
    min_q = int(graph.get("min_questions", 2))

    def covered(cid: str) -> bool:
        # The graph's question counts decide (so a client fetches only the selected banks).
        return int(concepts[cid].get("questions", 0)) >= min_q

    if start not in concepts or not covered(start):
        return []
    distance: dict[str, int] = {start: 0}
    order: list[str] = [start]
    queue: deque[str] = deque([start])
    while queue:
        cid = queue.popleft()
        for p in concepts[cid]["prereqs"]:
            if p in concepts and p not in distance:
                distance[p] = distance[cid] + 1
                order.append(p)
                queue.append(p)
    discovery = {cid: i for i, cid in enumerate(order)}

    closure_cache: dict[str, set[str]] = {}

    def closure(cid: str) -> set[str]:
        if cid not in closure_cache:
            seen: set[str] = set()
            stack = list(concepts[cid]["prereqs"])
            while stack:
                x = stack.pop()
                if x in seen or x not in concepts:
                    continue
                seen.add(x)
                stack.extend(concepts[x]["prereqs"])
            closure_cache[cid] = seen
        return closure_cache[cid]

    selected = [start]
    max_d = max(distance.values())
    for d in range(1, max_d + 1):
        level = [c for c in order if distance[c] == d and covered(c)]
        if not level:
            continue
        room = max_concepts - len(selected)
        if room <= 0:
            break
        if len(level) <= room:
            selected.extend(level)
            continue
        score = {c: sum(1 for s in selected if c in closure(s)) for c in level}
        ranked = sorted(level, key=lambda c: (-score[c], discovery[c]))
        selected.extend(ranked[:room])
        break
    return selected


def session_prereqs(graph: Mapping[str, Any], selected: Sequence[str]) -> dict[str, list[str]]:
    """Rule 4: nearest selected ancestors, walking through unselected concepts."""
    concepts = {c["id"]: c for c in graph["concepts"]}
    chosen = set(selected)
    out: dict[str, list[str]] = {}
    for cid in selected:
        found: list[str] = []
        seen: set[str] = set()
        stack = list(reversed(concepts[cid]["prereqs"]))
        while stack:
            x = stack.pop()
            if x in seen or x not in concepts:
                continue
            seen.add(x)
            if x in chosen:
                if x not in found:
                    found.append(x)
                continue
            stack.extend(reversed(concepts[x]["prereqs"]))
        out[cid] = found
    return out


def _layers(selected: Sequence[str], prereqs: Mapping[str, Sequence[str]]) -> dict[str, int]:
    layer: dict[str, int] = {}

    def depth(cid: str) -> int:
        if cid not in layer:
            ps = prereqs[cid]
            layer[cid] = 0 if not ps else 1 + max(depth(p) for p in ps)
        return layer[cid]

    for cid in selected:
        depth(cid)
    return layer


def session_content(
    graph: Mapping[str, Any],
    bank: Mapping[str, Sequence[Mapping[str, Any]]],
    start: str,
    *,
    seed: int,
    class_lang: str,
    max_concepts: int = MAX_CONCEPTS,
    per_concept: int = PER_CONCEPT,
) -> dict[str, Any] | None:
    """The session pack (v2 content shape), or None if the start concept isn't covered."""
    selected = select_concepts(graph, start, max_concepts)
    if not selected:
        return None
    concepts = {c["id"]: c for c in graph["concepts"]}
    prereqs = session_prereqs(graph, selected)
    layer = _layers(selected, prereqs)
    index = {c: i for i, c in enumerate(selected)}
    ordered = sorted(selected, key=lambda c: (layer[c], index[c]))

    start_questions = list(bank[start])
    entry_q = start_questions[seed % len(start_questions)]

    out_concepts: list[dict[str, Any]] = []
    for cid in ordered:
        c = concepts[cid]
        rec: dict[str, Any] = {
            "id": cid,
            "layer": layer[cid],
            "prereqs": prereqs[cid],
            "name": dict(c["name"]),
            "statement": dict(c.get("statement", {})),
            "translation_status": dict(c.get("translation_status", {})),
        }
        src = _source(graph, c.get("source_id"))
        if src is not None:
            rec["source"] = src
        out_concepts.append(rec)

    out_questions: list[dict[str, Any]] = []
    for cid in ordered:
        n = 0
        for q in bank[cid]:
            if q["id"] == entry_q["id"]:
                continue
            if n >= per_concept:
                break
            out_questions.append(_question(graph, q))
            n += 1

    entry: dict[str, Any] = {
        "id": entry_id_for(entry_q["id"]),
        "persona": "learner",
        "concept": start,
        "class_language": class_lang,
        "text": dict(entry_q["text"]),
        "answer": entry_q["answer"],
        "answer_type": entry_q["answer_type"],
        "key_terms": [dict(t) for t in entry_q.get("key_terms", [])],
        "translation_status": dict(entry_q.get("translation_status", {})),
    }
    src = _source(graph, entry_q.get("source_id"))
    if src is not None:
        entry["source"] = src
    return {
        "version": graph["version"],
        "concepts": out_concepts,
        "questions": out_questions,
        "entries": [entry],
        "repairs": [],
    }


def _question(graph: Mapping[str, Any], q: Mapping[str, Any]) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "id": q["id"],
        "concept": q["concept"],
        "answer": q["answer"],
        "answer_type": q["answer_type"],
        "text": dict(q["text"]),
        "key_terms": [dict(t) for t in q.get("key_terms", [])],
        "mistakes": [],
        "translation_status": dict(q.get("translation_status", {})),
    }
    src = _source(graph, q.get("source_id"))
    if src is not None:
        rec["source"] = src
    return rec


def prior_for(suspects: Sequence[str], session: Mapping[str, Any]) -> dict[str, float] | None:
    """Engine prior weights for intake's suspects that made it into the session (or None)."""
    ids = {c["id"] for c in session["concepts"]}
    kept = [s for s in suspects if s in ids]
    return {s: SUSPECT_WEIGHT for s in kept} if kept else None
