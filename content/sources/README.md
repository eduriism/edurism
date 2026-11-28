# content/sources: expert prerequisite graph

`graph.json` is the expert prerequisite graph for the three topics Edurism v2 covers. It was
extracted by `backend/scripts/extract_graph.py`, with no AI involved and no edges added by hand.

## Source

- **Dataset:** Learning Commons Knowledge Graph **v1.17.0**, Math Coherence Map. Docs:
  <https://docs.learningcommons.org/knowledge-graph/datasets/math-coherence-map>. Exports:
  <https://cdn.learningcommons.org/knowledge-graph/v1.17.0/exports/> (`nodes.jsonl`,
  `relationships.jsonl`).
- **Input files** (pre-filtered extracts of that export, made on 2026-11-28 by the project
  coordinator):
  - `cm_nodes.jsonl`: 406 Common Core maths `StandardsFrameworkItem` nodes that take part in the
    Coherence Map (349 with `statementType` "Standard" and 57 "Component", e.g. `8.EE.C.7.b`).
  - `lp_rels.jsonl`: the 1,041 learning-progression relationships between them, made up of 757
    `buildsTowards` (directional) and 284 `relatesTo` (non-directional).
- **Copy in the repo:** `coherence_map_subset.jsonl` holds the 50 node records and the 69
  `buildsTowards` records the extraction needs, kept verbatim. That is every selected standard,
  plus every standard on the level where a topic was cut, plus the `buildsTowards` edges between
  them. Re-running the script on this file alone reproduces `graph.json` byte for byte, and
  `backend/tests/test_graph_extract.py` checks that.

### What `buildsTowards` means

In the Knowledge Graph's own words, a `buildsTowards` relationship "indicates that proficiency in
one entity supports the likelihood of success in another, capturing a directional progression
without requiring strict prerequisite order". In short, it means **"supports success in"**. In the
UI and docs we say "builds towards", never "strict prerequisite". `relatesTo` edges are **not**
used.

## How it was extracted

```bash
cd backend
python -m scripts.extract_graph path/to/cm_nodes.jsonl path/to/lp_rels.jsonl \
    --out ../content/sources/graph.json \
    --subset-out ../content/sources/coherence_map_subset.jsonl
# reproduce from the committed subset:
python -m scripts.extract_graph ../content/sources/coherence_map_subset.jsonl \
    ../content/sources/coherence_map_subset.jsonl --out /tmp/graph.json
```

For each topic target:

1. **Verify the code exists.** All three targets exist in v1.17.0: `HSS-CP.A.3`, `8.EE.C.7.b`
   and `3.MD.C.7.b`. No substitution was needed.
2. **Collect the ancestors** of the target through `buildsTowards` edges only, grouped by
   breadth-first distance from the target (nearest first).
3. **Bound the size** to at most **12 standards per topic**, target included:
   - Whole distance levels are kept for as long as they fit.
   - At the first level that doesn't fit, the script keeps only "hubs": standards that build
     towards at least two already-selected standards, most-connected first, then the higher grade,
     then the code.
   - Every other standard on that level is dropped together with its **whole branch** (all of its
     ancestors). No chain is cut in the middle and no edge is invented.
4. **Fallback target:** `HSS-CP.B.6` is the contract's fallback for conditional probability. It is
   added as an extra concept because all of its `buildsTowards` parents (`7.SP.C.8`, `HSS-CP.A.1`
   and `HSS-CP.A.3`) are already selected. The topic records it as `fallback_target`.
5. **Merge** the topics into one graph. `prereqs` are all `buildsTowards` edges between selected
   standards. `layer` is the longest path from a root inside the selected graph, where 0 means no
   prereqs. The three topics share no standards.
6. **Check:** the graph is acyclic (every prereq has a lower layer), and every concept builds
   towards its topic's target. The script refuses to write the file otherwise.

Concept fields:

- `id`: `ccss_` + the statement code lowercased, with every non-alphanumeric run replaced by `_`.
- `statement`: the official standard text, verbatim from the KG, including its `$…$` LaTeX.
- `name_en`: a short label (at most about 8 words) taken from the wording of that standard, with
  `source.note = "label shortened from the standard text"`.
- `source.url`: the v1.17.0 export the record came from. The records' `caseIdentifierURI` links
  (satchelcommons.com) returned 404 when checked on 2026-11-28, so they aren't cited.

## Counts per topic

| Topic (entry) | Target | Ancestors in KG | Selected | Edges | Cut |
|---|---|---|---|---|---|
| Conditional probability (`entry_cond_prob`) | `HSS-CP.A.3` | 82 | 11 + fallback `HSS-CP.B.6` = 12 | 17 | depth 6 (4 standards, no hubs) and 68 deeper ancestors dropped |
| Solving linear equations (`entry_linear_eq`) | `8.EE.C.7.b` | 119 | 12 | 18 | depth 3: 4 hubs kept, 9 standards dropped, plus 99 deeper ancestors |
| Area of rectangles (`entry_area_rect`) | `3.MD.C.7.b` | 14 | 9 | 8 | depth 6 (4 standards, no hubs) and 2 deeper ancestors dropped |
| **Total** | | | **33 concepts** | **43** | |

Main chains, read as "builds towards" (the full edge list is `edges_used` in `graph.json`):

- **Conditional probability:**
  - 7.SP.C.5 → 7.SP.C.6 → 7.SP.C.7 → 7.SP.C.8 → HSS-CP.A.1 → HSS-CP.A.3 (→ HSS-CP.B.6)
  - 6.RP.A.2 → 7.RP.A.1 → 7.RP.A.2 → 7.RP.A.3 → 7.SP.C.6, 7.SP.C.7 and 7.SP.C.8
  - 6.RP.A.3 → 7.RP.A.2 and 7.RP.A.3
- **Linear equations:**
  - 5.OA.A.2 → 6.EE.A.2 → 6.EE.A.3 and 6.EE.A.4 → 7.EE.A.1 → 8.EE.C.7.b
  - 3.OA.B.5 and 6.NS.B.4 → 6.EE.A.3 and 6.EE.A.4
  - 6.EE.A.2 → 6.EE.B.6 → 7.EE.B.4.a → 8.EE.C.7.b
  - 6.EE.B.7 and 7.NS.A.3 → 7.EE.B.4.a
- **Area:**
  - K.G.B.6 → 1.G.A.2 → 3.MD.C.5 → 3.MD.C.6 → 3.MD.C.7.a → 3.MD.C.7.b
  - 1.MD.A.2 → 2.MD.A.1 → 3.MD.C.5
  - 2.G.A.2 → 3.MD.C.6

Dropped at the cut level:

- **Conditional probability:** 4.OA.A.2, 5.NF.B.3, 5.NF.B.7 and 6.RP.A.1.
- **Linear equations:** 1.OA.B.3, 4.OA.A.3, 5.NF.A.1, 5.NF.B.4, 6.NS.A.1, 6.NS.B.3, 7.NS.A.1.d,
  7.NS.A.2.c and 7.NS.A.2.d. 1.OA.B.3 is also a hub, but it ranked fifth when only four places
  were left.
- **Area:** 1.MD.A.1, K.G.A.1, K.G.A.2 and K.G.A.3.

Downstream, a concept needs at least 2 sourced questions to stay in the pack. Concepts with fewer
are dropped and their edges rewired transitively, only through edges in this graph (see the v2
contract). The content build does that, not this file.

## Licence and attribution

- **Knowledge Graph export:** CC BY 4.0 (<https://creativecommons.org/licenses/by/4.0/>).
  "Knowledge Graph is provided by Learning Commons under the CC BY-4.0 license."
- **Learning progressions** (the `buildsTowards` and `relatesTo` edges): CC0. "Learning Commons
  received learning progressions under CC0 from Student Achievement Partners." They are based on
  the Student Achievement Partners Coherence Map for the Common Core State Standards for
  Mathematics.
- **Standards text** (`statement`): Common Core State Standards for Mathematics, CC BY 4.0, via
  Common Good Learning Tools. "Common Core Mathematics standards provided by Common Good Learning
  Tools available at <https://corestandards.org/wp-content/uploads/2023/09/Math_Standards1.pdf>."

The attribution statements above are quoted from the records' `attributionStatement` fields.
Each concept's `source.attribution` in `graph.json` carries the statement from its own record.
