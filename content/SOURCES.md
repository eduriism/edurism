# Sources and credits

Edurism's maths content is **curated, not generated**. No question, answer, explanation or concept label is written by AI. This page credits where the content comes from and lists the licences we accept. Every concept, question and entry in `content/content.json` also carries its own `source` object (name, URL, licence, and whether it was adapted), as defined in `docs/DECISIONS.md` ("Data contract").

## The concept map

**Math Coherence Map**, by **Student Achievement Partners**, via the **Learning Commons Knowledge Graph v1.17.0**.

- Dataset documentation: https://docs.learningcommons.org/knowledge-graph/datasets/math-coherence-map
- Exports: https://cdn.learningcommons.org/knowledge-graph/v1.17.0/exports/
- **Licences:** the learning progressions were released by Student Achievement Partners under **CC0**; the Knowledge Graph export is provided by Learning Commons under **CC BY 4.0**. Attribution, as the data states it: *"Knowledge Graph is provided by Learning Commons under the CC BY-4.0 license. Learning Commons received learning progressions under CC0 from Student Achievement Partners."*
- **Standards text:** the Common Core State Standards for Mathematics, provided by Common Good Learning Tools, **CC BY 4.0** (https://corestandards.org/wp-content/uploads/2023/09/Math_Standards1.pdf). Each concept's `source.statement` holds the official standard text; the short label shown in the app is shortened from it (`source.note`).
- **What we use:** only the directional `buildsTowards` relationships ("proficiency in one supports success in the other") become prerequisites. We never add a link that isn't in the data, and we call them "builds towards" links, not strict prerequisites. How the subgraph was extracted, with exact counts: [`sources/README.md`](sources/README.md) (script: `backend/scripts/extract_graph.py`).

## Questions and entry problems

Every question and entry problem comes from a cited, openly licensed source page that a team member opened. The full list, item by item, with each source's URL and licence: **[`sources/QUESTIONS.md`](sources/QUESTIONS.md)**.

- Wording is kept verbatim. If an item had to be changed (for example a multi-part problem reduced to one part, or units removed from the answer), it is marked `adapted: true` and the change is described in `source.note`.
- Answers come from the source's answer key. Where a source has none, the answer is computed and verified in code (sympy / exact fractions) and marked `adapted: true`, with the note "answer computed and verified by code".
- Items under **CC BY-SA** are marked as such in `sources/QUESTIONS.md`; share-alike applies to those items and their translations.

## Translations

English is the source language. German, Turkish, Spanish and any language translated on demand are **machine translations** (Amazon Bedrock), checked in code (same numbers, same maths, same key terms, answer unchanged) and marked `machine`. They are translations of the sourced items above, under the same licence as the original item.

## Licences we accept

| Accepted | Not accepted |
|---|---|
| CC0 | Anything **NC** (non-commercial) or **ND** (no derivatives) |
| CC BY 4.0, CC BY 3.0 | OpenStax (CC BY-NC-SA, and an explicit "no LLM ingestion" clause that conflicts with our AI translation) |
| CC BY-SA 4.0 (items marked) | Illustrative Mathematics **v.360** (CC BY-NC). IM's first edition / "IM K–12 Math" (CC BY 4.0) is accepted, checked page by page. |
| MIT | Eedi (no redistribution), Khan Academy, CK-12, ASSISTments |
| US public domain | PISA and TIMSS items (permission needed); the MATH / AoPS dataset |

Questions about a credit or a licence: open an issue in the repository.
