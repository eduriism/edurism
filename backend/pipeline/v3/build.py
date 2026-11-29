"""Assemble content/graph.json (contract v3) from the graph sources and the bank, then validate.

    python -m pipeline.v3.build            # write content/graph.json
    python -m pipeline.v3.build --check    # validate only (CI)

Inputs: content/sources/coherence_map_full.jsonl + school_labels.json (school part),
content/sources/university_graph.json (university part), content/sources/examples.json
(example problems for the start screen), content/sources/translations/<lang>.json (concept,
area and example translations, from pipeline.v3.translate_bank) and content/bank/*.json.

Every concept of both parts is kept (after `pipeline.v3.prune.MERGES` folds near-duplicates
together), also those without questions: intake can still place a
problem there and tell the learner it isn't covered yet. `questions` on a concept is the number
of bank questions it has; the app offers a concept only with at least MIN_QUESTIONS.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from collections import defaultdict, deque
from typing import Any

from pipeline.v3.common import (
    BANK_DIR,
    CONTRACT_VERSION,
    EXAMPLES,
    GRAPH_PATH,
    LEVELS,
    MIN_QUESTIONS,
    PREPARED_LANGS,
    TRANSLATIONS,
    read_json,
    write_json,
)
from pipeline.v3.lint import lint_question
from pipeline.v3.sources import SOURCE_IDS, SOURCES, all_areas, all_concepts


def source_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def load_translations() -> dict[str, dict[str, dict]]:
    """lang -> key -> {"hash", "text"} (keys: concept:<id>:name, area:<id>, example:<id>, ...)."""
    out: dict[str, dict[str, dict]] = {}
    for lang in PREPARED_LANGS:
        if lang == "en":
            continue
        out[lang] = read_json(TRANSLATIONS / f"{lang}.json", {}) or {}
    return out


def localize(en: str, key: str, tr: dict[str, dict[str, dict]]) -> tuple[dict, dict]:
    """(text per lang, translation_status per lang) for one English string."""
    text = {"en": en}
    status = {"en": "human"}
    h = source_hash(en)
    for lang, items in tr.items():
        rec = items.get(key)
        if rec and rec.get("hash") == h and rec.get("text"):
            text[lang] = rec["text"]
            status[lang] = "machine"
    return text, status


def layers(ids: list[str], prereqs: dict[str, list[str]]) -> dict[str, int]:
    """Longest path from a root; raises on a cycle."""
    indeg = {c: 0 for c in ids}
    out: dict[str, list[str]] = defaultdict(list)
    for c in ids:
        for p in prereqs[c]:
            indeg[c] += 1
            out[p].append(c)
    layer = dict.fromkeys(ids, 0)
    queue = deque(c for c in ids if indeg[c] == 0)
    seen = 0
    while queue:
        c = queue.popleft()
        seen += 1
        for n in out[c]:
            layer[n] = max(layer[n], layer[c] + 1)
            indeg[n] -= 1
            if indeg[n] == 0:
                queue.append(n)
    if seen != len(ids):
        raise ValueError("the concept graph has a cycle")
    return layer


def load_bank() -> dict[str, dict]:
    bank: dict[str, dict] = {}
    for path in sorted(BANK_DIR.glob("*.json")):
        data = read_json(path)
        bank[data["concept"]] = data
    return bank


def build() -> tuple[dict[str, Any], list[str]]:
    problems: list[str] = []
    tr = load_translations()
    concepts_en = all_concepts()
    areas_en = all_areas()
    area_ids = {a["id"] for a in areas_en}
    ids = [c["id"] for c in concepts_en]
    if len(set(ids)) != len(ids):
        problems.append("duplicate concept ids")
    id_set = set(ids)
    prereqs: dict[str, list[str]] = {}
    for c in concepts_en:
        bad = [p for p in c["prereqs"] if p not in id_set]
        if bad:
            problems.append(f"{c['id']}: unknown prereqs {bad}")
        prereqs[c["id"]] = [p for p in c["prereqs"] if p in id_set]
        if c["area"] not in area_ids:
            problems.append(f"{c['id']}: unknown area {c['area']}")
        if c["source_id"] not in SOURCE_IDS:
            problems.append(f"{c['id']}: unknown source {c['source_id']}")
    layer = layers(ids, prereqs)

    bank = load_bank()
    levels = {c["id"]: c["level"] for c in concepts_en}
    seen_q: set[str] = set()
    counts: dict[str, int] = {}
    for concept, data in bank.items():
        if concept not in id_set:
            problems.append(f"bank file for unknown concept {concept}")
            continue
        n = 0
        for q in data.get("questions", []):
            if q["id"] in seen_q:
                problems.append(f"duplicate question id {q['id']}")
            seen_q.add(q["id"])
            if q.get("concept") != concept:
                problems.append(f"{q['id']}: concept mismatch")
            if q.get("source_id") not in SOURCE_IDS:
                problems.append(f"{q['id']}: unknown source {q.get('source_id')}")
            issues = lint_question(q, levels[concept])
            if issues:
                problems.append(f"{q['id']}: " + "; ".join(issues))
            n += 1
        counts[concept] = n

    concepts: list[dict[str, Any]] = []
    for c in concepts_en:
        name, name_status = localize(c["name"]["en"], f"concept:{c['id']}:name", tr)
        statement, st_status = localize(c["statement"]["en"], f"concept:{c['id']}:statement", tr)
        status = {
            lang: "machine"
            if "machine" in (name_status.get(lang), st_status.get(lang))
            else "human"
            for lang in name
            if lang in statement
        }
        rec: dict[str, Any] = {
            "id": c["id"],
            "level": c["level"],
            "area": c["area"],
            "layer": layer[c["id"]],
            "prereqs": prereqs[c["id"]],
            "name": name,
            "statement": statement,
            "translation_status": status,
            "source_id": c["source_id"],
            "questions": counts.get(c["id"], 0),
        }
        if c.get("code"):
            rec["code"] = c["code"]
        if c.get("review"):
            rec["review"] = c["review"]
        concepts.append(rec)

    areas = []
    for a in areas_en:
        title, status = localize(a["title"]["en"], f"area:{a['id']}", tr)
        areas.append(
            {"id": a["id"], "level": a["level"], "title": title, "translation_status": status}
        )

    examples = []
    for ex in read_json(EXAMPLES, []) or []:
        text, status = localize(ex["text"], f"example:{ex['id']}", tr)
        examples.append(
            {"id": ex["id"], "level": ex["level"], "text": text, "translation_status": status}
        )

    level_titles = []
    for lid, en in LEVELS.items():
        title, status = localize(en, f"level:{lid}", tr)
        level_titles.append({"id": lid, "title": title, "translation_status": status})

    graph = {
        "version": CONTRACT_VERSION,
        "languages": list(PREPARED_LANGS),
        "min_questions": MIN_QUESTIONS,
        "sources": SOURCES,
        "levels": level_titles,
        "areas": areas,
        "concepts": concepts,
        "examples": examples,
    }
    return graph, problems


def summary(graph: dict) -> str:
    per_level: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for c in graph["concepts"]:
        row = per_level[c["level"]]
        row[0] += 1
        row[1] += c["questions"] >= graph["min_questions"]
        row[2] += c["questions"]
    lines = ["level          concepts  covered  questions"]
    for level, (n, cov, q) in per_level.items():
        lines.append(f"{level:<14} {n:>8} {cov:>8} {q:>10}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="validate only, write nothing")
    args = parser.parse_args(argv)
    graph, problems = build()
    print(summary(graph), file=sys.stderr)
    if problems:
        print(f"build: {len(problems)} problems", file=sys.stderr)
        for p in problems[:50]:
            print(f"  {p}", file=sys.stderr)
        return 1
    if not args.check:
        write_json(GRAPH_PATH, graph)
        print(f"build: wrote {GRAPH_PATH}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
