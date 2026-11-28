"""Tests for scripts/extract_graph.py on a tiny inline Coherence Map (no network)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.extract_graph import (
    TOPICS,
    CoherenceMap,
    build,
    check,
    concept_id,
    main,
    read_jsonl,
)

CONTENT_SOURCES = Path(__file__).resolve().parents[2] / "content" / "sources"


def node(code: str) -> dict:
    return {
        "type": "node",
        "identifier": f"id-{code}",
        "labels": ["StandardsFrameworkItem"],
        "properties": {
            "statementCode": code,
            "description": f"Official text of {code}.",
            "caseIdentifierURI": f"https://example.org/case/{code}",
            "attributionStatement": "KG attribution",
        },
    }


def rel(src: str, dst: str, label: str = "buildsTowards") -> dict:
    return {
        "type": "relationship",
        "identifier": f"rel-{src}-{dst}-{label}",
        "label": label,
        "properties": {},
        "source_identifier": f"id-{src}",
        "target_identifier": f"id-{dst}",
    }


# T <- A, B;  A <- C, D;  B <- D, E;  C <- F;  E <- G;  X relatesTo T (ignored);  Y unrelated.
CODES = ["T", "A", "B", "C", "D", "E", "F", "G", "X", "Y", "T2"]
EDGES = [("A", "T"), ("B", "T"), ("C", "A"), ("D", "A"), ("D", "B"), ("E", "B")]
EDGES += [("F", "C"), ("G", "E"), ("T", "T2"), ("A", "T2")]
LABELS = {c: f"Label {c}" for c in CODES}


def topic(target: str = "T", fallback: str | None = None) -> dict:
    return {
        "entry_id": "entry_x",
        "target": target,
        "fallback": fallback,
        "title_en": "Topic",
        "aliases_en": ["alias"],
    }


@pytest.fixture
def cmap() -> CoherenceMap:
    nodes = {f"id-{c}": node(c) for c in CODES}
    rels = [rel(s, d) for s, d in EDGES] + [rel("X", "T", "relatesTo")]
    return CoherenceMap(nodes, {r["identifier"]: r for r in rels})


def codes(graph: dict) -> set[str]:
    return {c["code"] for c in graph["concepts"]}


def test_concept_id_rule() -> None:
    assert concept_id("7.SP.C.5") == "ccss_7_sp_c_5"
    assert concept_id("HSS-CP.A.3") == "ccss_hss_cp_a_3"
    assert concept_id("8.EE.C.7.b") == "ccss_8_ee_c_7_b"


def test_full_ancestor_subgraph_uses_builds_towards_only(cmap: CoherenceMap) -> None:
    graph, _ = build(cmap, [topic()], cap=20, labels=LABELS)
    assert codes(graph) == {"T", "A", "B", "C", "D", "E", "F", "G"}  # no X (relatesTo), no Y
    by_code = {c["code"]: c for c in graph["concepts"]}
    assert by_code["T"]["prereqs"] == ["ccss_a", "ccss_b"]
    assert by_code["T"]["layer"] == 3  # longest path F -> C -> A -> T
    assert by_code["D"]["layer"] == 0
    assert graph["topics"][0]["target"] == "ccss_t"
    assert len(graph["edges_used"]) == 8
    check(graph)


def test_cap_keeps_whole_levels_then_hubs_and_drops_whole_branches(cmap: CoherenceMap) -> None:
    # Levels: {T}, {A, B}, {C, D, E}, {F, G}. Cap 4: level 2 doesn't fit, D is the only hub
    # (builds towards A and B), so C and E are dropped with their branches (F, G).
    graph, report = build(cmap, [topic()], cap=4, labels=LABELS)
    assert codes(graph) == {"T", "A", "B", "D"}
    last = report["topics"][0]["levels"][-1]
    assert last["kept"] == ["D"]
    assert last["dropped"] == ["C", "E"]
    assert last["deeper_dropped"] == 2
    check(graph)


def test_fallback_target_added_or_substituted(cmap: CoherenceMap) -> None:
    graph, _ = build(cmap, [topic(fallback="T2")], cap=20, labels=LABELS)
    assert graph["topics"][0]["fallback_target"] == "ccss_t2"
    assert "T2" in codes(graph)

    graph, report = build(cmap, [topic(target="MISSING", fallback="A")], cap=20, labels=LABELS)
    assert graph["topics"][0]["target"] == "ccss_a"
    assert report["topics"][0]["substituted_for"] == "MISSING"
    with pytest.raises(ValueError):
        build(cmap, [topic(target="MISSING")], labels=LABELS)


def test_missing_label_is_an_error(cmap: CoherenceMap) -> None:
    with pytest.raises(ValueError, match="no name_en label"):
        build(cmap, [topic()], labels={"T": "only T"})


def test_cycle_is_rejected() -> None:
    nodes = {f"id-{c}": node(c) for c in ["P", "Q", "R"]}
    rels = [rel("P", "Q"), rel("Q", "P"), rel("P", "R")]
    cyclic = CoherenceMap(nodes, {r["identifier"]: r for r in rels})
    with pytest.raises(ValueError, match="cycle"):
        build(cyclic, [topic(target="R")], labels={c: c for c in "PQR"})


def test_check_rejects_unconnected_concept(cmap: CoherenceMap) -> None:
    graph, _ = build(cmap, [topic()], cap=20, labels=LABELS)
    graph["concepts"].append({"id": "ccss_y", "layer": 0, "prereqs": []})
    with pytest.raises(ValueError, match="does not build towards"):
        check(graph)


def test_cli_writes_graph_and_reproducible_subset(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("scripts.extract_graph.TOPICS", [topic()])
    monkeypatch.setattr("scripts.extract_graph.LABELS", LABELS)
    nodes_file = tmp_path / "nodes.jsonl"
    rels_file = tmp_path / "rels.jsonl"
    nodes_file.write_text("".join(json.dumps(node(c)) + "\n" for c in CODES), encoding="utf-8")
    rels_file.write_text("".join(json.dumps(rel(s, d)) + "\n" for s, d in EDGES), encoding="utf-8")
    out, subset, again = tmp_path / "g.json", tmp_path / "s.jsonl", tmp_path / "g2.json"
    assert (
        main(
            [
                str(nodes_file),
                str(rels_file),
                "--out",
                str(out),
                "--subset-out",
                str(subset),
                "--max-per-topic",
                "4",
            ]
        )
        == 0
    )
    assert main([str(subset), str(subset), "--out", str(again), "--max-per-topic", "4"]) == 0
    assert out.read_text(encoding="utf-8") == again.read_text(encoding="utf-8")


def test_committed_graph_matches_committed_subset(tmp_path: Path) -> None:
    """content/sources/graph.json is exactly what the script makes from the committed subset."""
    subset = CONTENT_SOURCES / "coherence_map_subset.jsonl"
    committed = json.loads((CONTENT_SOURCES / "graph.json").read_text(encoding="utf-8"))
    graph, _ = build(CoherenceMap(*read_jsonl([subset])), TOPICS)
    check(graph)
    assert graph == committed
    targets = {t["target"] for t in committed["topics"]}
    assert targets == {"ccss_hss_cp_a_3", "ccss_8_ee_c_7_b", "ccss_3_md_c_7_b"}
