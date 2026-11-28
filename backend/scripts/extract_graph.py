"""Extract the expert prerequisite graph for Edurism's covered topics from the
Learning Commons Knowledge Graph (v1.17.0) Math Coherence Map. Standard library only.

Usage (from backend/):

    python -m scripts.extract_graph NODES.jsonl RELS.jsonl \
        --out ../content/sources/graph.json \
        --subset-out ../content/sources/coherence_map_subset.jsonl

NODES / RELS are JSON Lines exports of the Knowledge Graph (records with "type": "node" or
"type": "relationship"). Both files are read the same way, so the committed subset file can be
passed as both arguments; it reproduces graph.json exactly (see content/sources/README.md).

Selection, per topic:
1. The target standard (or its fallback if the target code is missing from the data).
2. Its ancestors via `buildsTowards` edges only ("proficiency in A supports success in B"),
   ordered by breadth-first distance from the target (nearest first).
3. Whole distance levels are kept while the topic stays within `--max-per-topic` concepts.
   At the first level that doesn't fit, only "hubs" are kept: standards that build towards
   at least two already-selected concepts, most-connected first, then the higher grade, then
   the code, until the cap is reached. Every other standard at that level is dropped together
   with its whole branch (all of its ancestors), so no partial chains are left behind.
4. The fallback standard (if it exists and differs from the target) is added as well, when all
   of its `buildsTowards` parents are already selected, so the content agent can switch to it.

The graph is the union over all topics; `prereqs` are all `buildsTowards` edges between selected
standards. No edge is ever added that is not in the data. `layer` is the longest path from a
root inside the selected graph.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict, deque
from collections.abc import Iterable
from pathlib import Path
from typing import Any

KG_NAME = "Learning Commons Knowledge Graph v1.17.0, Math Coherence Map"
KG_URL = "https://docs.learningcommons.org/knowledge-graph/datasets/math-coherence-map"
KG_EXPORT_URL = "https://cdn.learningcommons.org/knowledge-graph/v1.17.0/exports/nodes.jsonl"
KG_ATTRIBUTION = (
    "Knowledge Graph is provided by Learning Commons under the CC BY-4.0 license. "
    "Learning Commons received learning progressions under CC0 from Student Achievement "
    "Partners. Common Core Mathematics standards provided by Common Good Learning Tools "
    "available at https://corestandards.org/wp-content/uploads/2023/09/Math_Standards1.pdf."
)
LABEL_NOTE = "label shortened from the standard text"
EDGE = "buildsTowards"
DEFAULT_MAX_PER_TOPIC = 12

TOPICS: list[dict[str, Any]] = [
    {
        "entry_id": "entry_cond_prob",
        "target": "HSS-CP.A.3",
        "fallback": "HSS-CP.B.6",
        "title_en": "Conditional probability",
        "aliases_en": [
            "conditional probability",
            "P(A given B)",
            "P(A|B)",
            "probability given",
            "two-way table",
            "dependent events",
        ],
    },
    {
        "entry_id": "entry_linear_eq",
        "target": "8.EE.C.7.b",
        "fallback": None,
        "title_en": "Solving linear equations",
        "aliases_en": [
            "linear equation",
            "solve for x",
            "equation",
            "unknown",
            "rearrange",
            "balance",
        ],
    },
    {
        "entry_id": "entry_area_rect",
        "target": "3.MD.C.7.b",
        "fallback": None,
        "title_en": "Area of rectangles (word problems)",
        "aliases_en": [
            "area",
            "rectangle",
            "length times width",
            "square metres",
            "garden",
            "floor",
        ],
    },
]

# Short English labels (max ~8 words), each taken from the wording of the official standard.
# Every selected standard must have one here, so a change in the selection is never silent.
LABELS: dict[str, str] = {
    # Conditional probability
    "HSS-CP.B.6": "Find conditional probability as a fraction of outcomes",
    "HSS-CP.A.3": "Understand conditional probability and independence",
    "HSS-CP.A.1": "Describe events as subsets of a sample space",
    "7.SP.C.8": "Find probabilities of compound events",
    "7.SP.C.7": "Develop a probability model to find probabilities",
    "7.SP.C.6": "Approximate probability from relative frequency",
    "7.SP.C.5": "Probability is a number between 0 and 1",
    "7.RP.A.3": "Solve multistep ratio and percent problems",
    "7.RP.A.2": "Recognize and represent proportional relationships",
    "7.RP.A.1": "Compute unit rates with ratios of fractions",
    "6.RP.A.3": "Use ratio and rate reasoning to solve problems",
    "6.RP.A.2": "Understand the concept of a unit rate",
    # Linear equations
    "8.EE.C.7.b": "Solve linear equations with rational number coefficients",
    "7.EE.A.1": "Add, subtract, factor and expand linear expressions",
    "7.EE.B.4.a": "Solve word problems with px + q = r",
    "6.EE.A.2": "Write, read and evaluate expressions with letters",
    "6.EE.A.3": "Apply properties of operations to generate equivalent expressions",
    "6.EE.A.4": "Identify when two expressions are equivalent",
    "6.EE.B.6": "Use variables to represent numbers in expressions",
    "6.EE.B.7": "Solve equations of the form x + p = q and px = q",
    "7.NS.A.3": "Solve problems with operations on rational numbers",
    "6.NS.B.4": "Find greatest common factor and least common multiple",
    "5.OA.A.2": "Write and interpret simple numerical expressions",
    "3.OA.B.5": "Apply properties of operations to multiply and divide",
    # Area of rectangles
    "3.MD.C.7.b": "Multiply side lengths to find areas of rectangles",
    "3.MD.C.7.a": "Find rectangle area by tiling",
    "3.MD.C.6": "Measure areas by counting unit squares",
    "3.MD.C.5": "Recognize area as an attribute of plane figures",
    "2.G.A.2": "Partition a rectangle into rows and columns",
    "2.MD.A.1": "Measure the length of an object",
    "1.G.A.2": "Compose two-dimensional shapes",
    "1.MD.A.2": "Express length as a whole number of units",
    "K.G.B.6": "Compose simple shapes to form larger shapes",
}


def concept_id(code: str) -> str:
    """`ccss_` + the statement code lowercased, every non-alphanumeric run replaced by `_`."""
    return "ccss_" + re.sub(r"[^a-z0-9]+", "_", code.lower())


def read_jsonl(paths: Iterable[Path]) -> tuple[dict[str, dict], dict[str, dict]]:
    """All node and relationship records of the given files, keyed by identifier."""
    nodes: dict[str, dict] = {}
    rels: dict[str, dict] = {}
    for path in paths:
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                rec = json.loads(line)
                if rec.get("type") == "node":
                    nodes[rec["identifier"]] = rec
                elif rec.get("type") == "relationship":
                    rels[rec["identifier"]] = rec
    return nodes, rels


def grade_rank(code: str) -> int:
    """K = 0, 1..8 = grade, high school (HS...) = 9. Used only for tie-breaking."""
    head = code.split(".", 1)[0]
    if head == "K":
        return 0
    if head.isdigit():
        return int(head)
    return 9


class CoherenceMap:
    """Standards keyed by statement code with their `buildsTowards` parents and children."""

    def __init__(self, nodes: dict[str, dict], rels: dict[str, dict]) -> None:
        self.records: dict[str, dict] = {}
        code_of: dict[str, str] = {}
        for ident, rec in nodes.items():
            code = rec["properties"].get("statementCode")
            if code:
                self.records[code] = rec
                code_of[ident] = code
        self.parents: dict[str, set[str]] = defaultdict(set)
        self.children: dict[str, set[str]] = defaultdict(set)
        self.edge_records: dict[tuple[str, str], dict] = {}
        for rec in rels.values():
            if rec.get("label") != EDGE:
                continue
            src = code_of.get(rec["source_identifier"])
            dst = code_of.get(rec["target_identifier"])
            if src is None or dst is None:
                continue
            self.parents[dst].add(src)
            self.children[src].add(dst)
            self.edge_records[(src, dst)] = rec

    def __contains__(self, code: str) -> bool:
        return code in self.records

    def levels(self, target: str) -> list[list[str]]:
        """Ancestors of `target` grouped by BFS distance (level 0 = the target itself)."""
        dist = {target: 0}
        queue = deque([target])
        while queue:
            code = queue.popleft()
            for parent in sorted(self.parents[code]):
                if parent not in dist:
                    dist[parent] = dist[code] + 1
                    queue.append(parent)
        out: list[list[str]] = [[] for _ in range(max(dist.values()) + 1)]
        for code, d in dist.items():
            out[d].append(code)
        return [sorted(level) for level in out]


def select_topic(cmap: CoherenceMap, target: str, cap: int) -> tuple[list[str], dict[str, Any]]:
    """The selected standards for one topic and a report of what was kept and dropped."""
    levels = cmap.levels(target)
    selected: list[str] = []
    report: dict[str, Any] = {"ancestors_total": sum(map(len, levels)) - 1, "levels": []}
    for depth, level in enumerate(levels):
        if len(selected) + len(level) <= cap:
            selected.extend(level)
            report["levels"].append({"depth": depth, "kept": level, "dropped": []})
            continue
        chosen = set(selected)
        hubs = [c for c in level if len(cmap.children[c] & chosen) >= 2]
        hubs.sort(key=lambda c: (-len(cmap.children[c] & chosen), -grade_rank(c), c))
        kept = sorted(hubs[: cap - len(selected)])
        selected.extend(kept)
        dropped = [c for c in level if c not in kept]
        deeper = sum(len(lv) for lv in levels[depth + 1 :])
        report["levels"].append(
            {"depth": depth, "kept": kept, "dropped": dropped, "deeper_dropped": deeper}
        )
        break
    return selected, report


def layers(codes: set[str], edges: set[tuple[str, str]]) -> dict[str, int]:
    """Longest path from a root inside the selected graph; raises on a cycle."""
    indeg = {c: 0 for c in codes}
    out: dict[str, list[str]] = defaultdict(list)
    for src, dst in edges:
        indeg[dst] += 1
        out[src].append(dst)
    layer = dict.fromkeys(codes, 0)
    queue = deque(sorted(c for c, d in indeg.items() if d == 0))
    seen = 0
    while queue:
        code = queue.popleft()
        seen += 1
        for nxt in out[code]:
            layer[nxt] = max(layer[nxt], layer[code] + 1)
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)
    if seen != len(codes):
        raise ValueError("buildsTowards subgraph contains a cycle")
    return layer


def concept_source(rec: dict) -> dict[str, Any]:
    props = rec["properties"]
    code = props["statementCode"]
    return {
        "name": f"Common Core State Standards for Mathematics, {code} ({KG_NAME})",
        # The record actually used is in the v1.17.0 export; its caseIdentifierURI returns 404.
        "url": KG_EXPORT_URL,
        "license": "CC BY 4.0",
        "attribution": props.get("attributionStatement") or KG_ATTRIBUTION,
        "code": code,
        "statement": props["description"],
        "adapted": False,
        "note": LABEL_NOTE,
    }


def build(
    cmap: CoherenceMap,
    topics: list[dict[str, Any]],
    cap: int = DEFAULT_MAX_PER_TOPIC,
    labels: dict[str, str] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """(graph.json object, report). `labels` defaults to LABELS."""
    labels = LABELS if labels is None else labels
    selected: set[str] = set()
    topics_out: list[dict[str, Any]] = []
    report: dict[str, Any] = {"topics": []}
    for topic in topics:
        target, fallback = topic["target"], topic.get("fallback")
        substituted = None
        if target not in cmap:
            if not fallback or fallback not in cmap:
                raise ValueError(f"target {target} (fallback {fallback}) not in the data")
            substituted, target, fallback = target, fallback, None
        codes, topic_report = select_topic(cmap, target, cap)
        selected.update(codes)
        out = {
            "entry_id": topic["entry_id"],
            "target": concept_id(target),
            "title_en": topic["title_en"],
            "aliases_en": list(topic["aliases_en"]),
        }
        fallback_added = None
        if (
            fallback
            and fallback != target
            and fallback in cmap
            and cmap.parents[fallback] <= set(codes)
        ):
            selected.add(fallback)
            out["fallback_target"] = concept_id(fallback)
            fallback_added = fallback
        topics_out.append(out)
        report["topics"].append(
            {
                "entry_id": topic["entry_id"],
                "target": target,
                "substituted_for": substituted,
                "fallback_added": fallback_added,
                "codes": codes,
                **topic_report,
            }
        )

    edges = {(s, d) for (s, d) in cmap.edge_records if s in selected and d in selected}
    layer = layers(selected, edges)
    missing = sorted(c for c in selected if c not in labels)
    if missing:
        raise ValueError(f"no name_en label for: {', '.join(missing)}")

    order = sorted(selected, key=lambda c: (layer[c], c))
    concepts = []
    for code in order:
        rec = cmap.records[code]
        concepts.append(
            {
                "id": concept_id(code),
                "code": code,
                "name_en": labels[code],
                "statement": rec["properties"]["description"],
                "layer": layer[code],
                "prereqs": sorted(concept_id(s) for (s, d) in edges if d == code),
                "source": concept_source(rec),
            }
        )
    graph = {
        "source": {
            "name": KG_NAME,
            "url": KG_URL,
            "license": "CC BY 4.0",
            "attribution": KG_ATTRIBUTION,
            "note": (
                "Only buildsTowards edges are used. buildsTowards means proficiency in one "
                "standard supports success in another; it is not a strict prerequisite order."
            ),
        },
        "topics": topics_out,
        "concepts": concepts,
        "edges_used": sorted([concept_id(s), concept_id(d)] for (s, d) in edges),
    }
    report["concepts"] = len(concepts)
    report["edges"] = len(edges)
    report["selected"] = sorted(selected)
    report["edge_codes"] = sorted(edges)
    return graph, report


def subset_records(cmap: CoherenceMap, report: dict[str, Any]) -> list[dict]:
    """The records needed to reproduce the selection: every selected standard, every standard
    at the last (cut) level of each topic, and the buildsTowards edges between them."""
    keep = set(report["selected"])
    for topic in report["topics"]:
        for level in topic["levels"]:
            keep.update(level["kept"])
            keep.update(level["dropped"])
    nodes = [cmap.records[c] for c in sorted(keep)]
    rels = [cmap.edge_records[e] for e in sorted(cmap.edge_records) if set(e) <= keep]
    return nodes + rels


def check(graph: dict[str, Any]) -> None:
    """Acyclic (layers strictly increase along edges) and every concept reaches a target."""
    ids = {c["id"]: c for c in graph["concepts"]}
    for c in graph["concepts"]:
        for p in c["prereqs"]:
            if p not in ids or ids[p]["layer"] >= c["layer"]:
                raise ValueError(f"bad edge {p} -> {c['id']}")
    children: dict[str, set[str]] = defaultdict(set)
    for src, dst in graph["edges_used"]:
        children[src].add(dst)
    targets = set()
    for t in graph["topics"]:
        targets.add(t["target"])
        if "fallback_target" in t:
            targets.add(t["fallback_target"])
    for cid in ids:
        seen, stack = {cid}, [cid]
        while stack:
            for nxt in children[stack.pop()] - seen:
                seen.add(nxt)
                stack.append(nxt)
        if not seen & targets:
            raise ValueError(f"{cid} does not build towards any topic target")


def summary(report: dict[str, Any]) -> str:
    lines = []
    for t in report["topics"]:
        lines.append(
            f"{t['entry_id']}: target {t['target']}, {len(t['codes'])} standards selected "
            f"of {t['ancestors_total']} ancestors + target"
        )
        if t["substituted_for"]:
            lines.append(f"  target {t['substituted_for']} missing, used {t['target']}")
        if t["fallback_added"]:
            lines.append(f"  fallback {t['fallback_added']} added")
        for lv in t["levels"]:
            line = f"  depth {lv['depth']}: kept {', '.join(lv['kept']) or '-'}"
            if lv["dropped"] or "deeper_dropped" in lv:
                line += (
                    f"; dropped {', '.join(lv['dropped']) or '-'}"
                    f" (+{lv.get('deeper_dropped', 0)} deeper ancestors)"
                )
            lines.append(line)
    lines.append(f"total: {report['concepts']} concepts, {report['edges']} buildsTowards edges")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("nodes", type=Path, help="nodes JSONL (e.g. cm_nodes.jsonl)")
    parser.add_argument("rels", type=Path, help="relationships JSONL (e.g. lp_rels.jsonl)")
    parser.add_argument("--out", type=Path, required=True, help="graph.json to write")
    parser.add_argument("--subset-out", type=Path, help="JSONL subset of the records used")
    parser.add_argument("--max-per-topic", type=int, default=DEFAULT_MAX_PER_TOPIC)
    args = parser.parse_args(argv)

    nodes, rels = read_jsonl([args.nodes, args.rels])
    cmap = CoherenceMap(nodes, rels)
    graph, report = build(cmap, TOPICS, args.max_per_topic)
    check(graph)
    text = json.dumps(graph, ensure_ascii=False, indent=2) + "\n"
    args.out.write_text(text, encoding="utf-8", newline="\n")
    if args.subset_out:
        recs = subset_records(cmap, report)
        text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs)
        args.subset_out.write_text(text, encoding="utf-8", newline="\n")
    print(summary(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
