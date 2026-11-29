"""pipeline.v3.prune: merged concepts are gone everywhere, the graph stays acyclic and connected."""

from __future__ import annotations

import json

from pipeline.v3.build import layers
from pipeline.v3.common import BANK_DIR, GRAPH_PATH, MIN_QUESTIONS
from pipeline.v3.prune import MAX_PER_CONCEPT, MERGES, apply_merges, quality_issues, resolve


def _graph() -> dict:
    return json.loads(GRAPH_PATH.read_text(encoding="utf-8"))


def test_merged_concepts_are_gone() -> None:
    graph = _graph()
    ids = {c["id"] for c in graph["concepts"]}
    assert not ids & set(MERGES)
    assert all(resolve(d) in ids for d in MERGES)
    for c in graph["concepts"]:
        assert not set(c["prereqs"]) & set(MERGES)
    assert not any((BANK_DIR / f"{d}.json").exists() for d in MERGES)


def test_graph_acyclic_and_banks_capped() -> None:
    graph = _graph()
    ids = [c["id"] for c in graph["concepts"]]
    layers(ids, {c["id"]: c["prereqs"] for c in graph["concepts"]})  # raises on a cycle
    for c in graph["concepts"]:
        assert c["questions"] <= MAX_PER_CONCEPT
    assert sum(c["questions"] >= MIN_QUESTIONS for c in graph["concepts"]) > 300


def test_apply_merges_rewires_without_cycles() -> None:
    concepts = [
        {"id": "a", "prereqs": []},
        {"id": "ccss_3_md_c_7_a", "prereqs": ["a"]},
        {"id": "ccss_3_md_c_7_b", "prereqs": ["ccss_3_md_c_7_a"]},
        {"id": "c", "prereqs": ["ccss_3_md_c_7_a"]},
    ]
    out = {c["id"]: c["prereqs"] for c in apply_merges(concepts)}
    assert out == {"a": [], "ccss_3_md_c_7_b": ["a"], "c": ["ccss_3_md_c_7_b"]}


def test_quality_rules() -> None:
    def q(text: str) -> dict:
        return {"id": "x", "text": {"en": text}}

    assert quality_issues(q("Is 63 a multiple of 7? Answer 1 for yes and 0 for no."))
    assert quality_issues(q("Solve $3(x + -1) = 12$."))
    assert quality_issues(q("How many? Explain how you worked it out."))
    assert not quality_issues(q("The ratio of juice to water is 3 : 4. How much juice per litre?"))
    assert not quality_issues(q("What is $3.42 \\times 10^{2}$?"))
