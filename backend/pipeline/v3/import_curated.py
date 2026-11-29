"""Move the curated v2 questions (content/content.json) into the v3 bank.

    python -m pipeline.v3.import_curated

Each question and entry problem of the v2 pack becomes a bank question of its concept with
`origin: "imported"`, its translations kept, and its licence moved to the source registry
(`source_id`) plus a short `source_ref` (page name and URL) for the credits page. Items that
fail the v3 checks (pipeline.v3.lint: too long, needs a table or picture, ...) are skipped and
listed. Re-running replaces the imported questions and keeps the generated ones.
"""

from __future__ import annotations

import sys

from pipeline.v3.common import (
    BANK_DIR,
    CONTENT_DIR,
    SRC_GSM8K,
    SRC_IM_68,
    SRC_IM_912,
    SRC_IM_K5,
    read_json,
    write_json,
)
from pipeline.v3.lint import lint_question
from pipeline.v3.sources import all_concepts


def source_id_for(name: str) -> str:
    if "IM 6–8" in name:
        return SRC_IM_68
    if "IM 9–12" in name:
        return SRC_IM_912
    if "IM K–5" in name:
        return SRC_IM_K5
    if name.startswith("GSM8K"):
        return SRC_GSM8K
    raise ValueError(f"no registry source for {name!r}")


def main() -> int:
    v2 = read_json(CONTENT_DIR / "content.json")
    if v2 is None:
        print("import: content/content.json not found (already imported?)", file=sys.stderr)
        return 1
    levels = {c["id"]: c["level"] for c in all_concepts()}
    by_concept: dict[str, list[dict]] = {}
    skipped: list[str] = []
    for item in [*v2["questions"], *v2["entries"]]:
        concept = item["concept"]
        if concept not in levels:
            skipped.append(f"{item['id']}: unknown concept {concept}")
            continue
        src = item["source"]
        q = {
            "id": item["id"],
            "concept": concept,
            "answer": item["answer"],
            "answer_type": item["answer_type"],
            "text": item["text"],
            "key_terms": item.get("key_terms", []),
            "translation_status": item.get("translation_status", {"en": "human"}),
            "source_id": source_id_for(src["name"]),
            "source_ref": {"name": src["name"], "url": src.get("url", "")},
            "origin": "imported",
            "review": "human",
        }
        problems = lint_question(q, levels[concept])
        if problems:
            skipped.append(f"{item['id']}: " + "; ".join(problems))
            continue
        by_concept.setdefault(concept, []).append(q)
    for concept, questions in by_concept.items():
        path = BANK_DIR / f"{concept}.json"
        old = read_json(path, {"concept": concept, "questions": []})
        generated = [q for q in old.get("questions", []) if q.get("origin") != "imported"]
        write_json(path, {**old, "concept": concept, "questions": questions + generated})
    n = sum(len(v) for v in by_concept.values())
    print(
        f"import: {n} questions into {len(by_concept)} concepts; {len(skipped)} skipped",
        file=sys.stderr,
    )
    for line in skipped:
        print(f"  skipped {line}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
