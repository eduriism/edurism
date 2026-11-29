"""Fetch the whole Math Coherence Map from the Learning Commons Knowledge Graph export.

    python -m pipeline.v3.fetch_coherence_map [--out ../content/sources/coherence_map_full.jsonl]

Streams the two export files (about 1 GB together; nothing big is written to disk) and keeps:
  * every `buildsTowards` relationship authored by Student Achievement Partners (the learning
    progressions of the Coherence Map), and
  * every Common Core maths standard (`StandardsFrameworkItem`) that one of them touches.

The output is JSON Lines in the export's own record format, so `extract_graph.read_jsonl` and
`pipeline.v3.graph_school` read it directly. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from collections.abc import Iterator
from pathlib import Path

EXPORT = "https://cdn.learningcommons.org/knowledge-graph/v1.17.0/exports/"
EDGE = "buildsTowards"
AUTHOR = "Student Achievement Partners"
DEFAULT_OUT = (
    Path(__file__).resolve().parents[3] / "content" / "sources" / "coherence_map_full.jsonl"
)


def stream(url: str) -> Iterator[dict]:
    req = urllib.request.Request(url, headers={"User-Agent": "edurism-content-pipeline"})
    with urllib.request.urlopen(req, timeout=120) as resp:  # noqa: S310 (fixed https URL)
        for raw in resp:
            line = raw.strip()
            if line:
                yield json.loads(line)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--export", default=EXPORT, help="export base URL")
    args = parser.parse_args(argv)

    rels: list[dict] = []
    ids: set[str] = set()
    for rec in stream(args.export + "relationships.jsonl"):
        if rec.get("type") != "relationship" or rec.get("label") != EDGE:
            continue
        if rec.get("properties", {}).get("author") != AUTHOR:
            continue
        rels.append(rec)
        ids.add(rec["source_identifier"])
        ids.add(rec["target_identifier"])
    print(f"fetch: {len(rels)} {EDGE} relationships, {len(ids)} endpoints", file=sys.stderr)

    nodes: list[dict] = []
    for rec in stream(args.export + "nodes.jsonl"):
        if rec.get("type") != "node" or rec.get("identifier") not in ids:
            continue
        if "StandardsFrameworkItem" not in rec.get("labels", []):
            continue
        props = rec.get("properties", {})
        if props.get("academicSubject") != "Mathematics" or not props.get("statementCode"):
            continue
        nodes.append(rec)
    print(f"fetch: {len(nodes)} standards", file=sys.stderr)

    nodes.sort(key=lambda r: r["properties"]["statementCode"])
    rels.sort(key=lambda r: r["identifier"])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as fh:
        for rec in [*nodes, *rels]:
            fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
    print(f"fetch: wrote {args.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
