"""School part of the concept graph: the whole Math Coherence Map (K-8 and high school).

    python -m pipeline.v3.graph_school            # writes content/sources/school_labels.json
                                                  # (short labels, AI) for codes that lack one

`school_concepts()` is what `pipeline.v3.build` uses: one concept per Common Core standard of
content/sources/coherence_map_full.jsonl (from `pipeline.v3.fetch_coherence_map`), prereqs =
the map's `buildsTowards` edges, the official statement kept verbatim, and a short label
written by AI from that statement (cached in school_labels.json, so the build needs no network).
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from pipeline.v3.common import (
    COHERENCE_MAP,
    LLM,
    SCHOOL_LABELS,
    SRC_COHERENCE,
    read_json,
    school_area,
    school_concept_id,
    write_json,
)
from scripts.extract_graph import CoherenceMap, read_jsonl

LABEL_SYSTEM = (
    "You write short labels for maths learning standards, for a learning app used by pupils "
    "and students who may still be learning the language. A label names the skill in plain "
    "words: 3 to 8 words, no grade, no code, no full stop, sentence case, starting with a verb "
    "when natural (e.g. 'Add fractions with unlike denominators'). Inline maths between single "
    "dollar signs is allowed but rarely needed."
)
LABEL_SCHEMA = {
    "type": "object",
    "properties": {
        "labels": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"code": {"type": "string"}, "label": {"type": "string"}},
                "required": ["code", "label"],
            },
        }
    },
    "required": ["labels"],
}


def load_map() -> CoherenceMap:
    nodes, rels = read_jsonl([COHERENCE_MAP])
    return CoherenceMap(nodes, rels)


def _check_label(label: str) -> bool:
    words = label.split()
    return 2 <= len(words) <= 10 and len(label) <= 80 and not label.endswith(".")


def write_labels(llm: LLM, batch: int = 40, workers: int = 4) -> dict[str, str]:
    cmap = load_map()
    labels: dict[str, str] = read_json(SCHOOL_LABELS, {}) or {}
    todo = sorted(c for c in cmap.records if c not in labels)
    chunks = [todo[i : i + batch] for i in range(0, len(todo), batch)]

    def run(chunk: list[str]) -> dict[str, str]:
        lines = "\n".join(f"- {c}: {cmap.records[c]['properties']['description']}" for c in chunk)
        prompt = f"Write one label per standard. Return every code exactly once.\n\n{lines}"
        data = llm(prompt, LABEL_SCHEMA, tool="submit_labels", system=LABEL_SYSTEM, label="labels")
        out: dict[str, str] = {}
        for item in data.get("labels", []):
            code, label = item.get("code"), str(item.get("label", "")).strip()
            if code in chunk and _check_label(label):
                out[code] = label
        return out

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for got in pool.map(run, chunks):
            labels.update(got)
    write_json(SCHOOL_LABELS, dict(sorted(labels.items())))
    missing = [c for c in cmap.records if c not in labels]
    print(f"labels: {len(labels)} written, {len(missing)} missing", file=sys.stderr)
    return labels


def school_concepts() -> list[dict[str, Any]]:
    """Concept records (English only, contract v3 shape minus layer/questions)."""
    cmap = load_map()
    labels: dict[str, str] = read_json(SCHOOL_LABELS, {}) or {}
    out: list[dict[str, Any]] = []
    for code in sorted(cmap.records):
        props = cmap.records[code]["properties"]
        level, area, _ = school_area(code)
        out.append(
            {
                "id": school_concept_id(code),
                "code": code,
                "level": level,
                "area": area,
                "prereqs": sorted(school_concept_id(p) for p in cmap.parents.get(code, ())),
                "name": {"en": labels.get(code) or props["description"][:80]},
                "statement": {"en": props["description"]},
                "translation_status": {"en": "human"},
                "source_id": SRC_COHERENCE,
            }
        )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    write_labels(LLM(), workers=args.workers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
