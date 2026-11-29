# Content

**v3 (what the app reads):** `graph.json` (the concept graph: levels, areas, concepts, examples
and the source registry) and `bank/<concept id>.json` (the question bank). Format:
docs/DECISIONS.md, "Data contract v3". `content.json` is the v2 pack, kept for the engine
benchmark and parity tests only.

## Rebuilding v3 (from `backend/`, AWS profile with Bedrock access)

```bash
export AWS_PROFILE=edurism AWS_REGION=eu-west-1 BEDROCK_MODEL_ID=eu.anthropic.claude-haiku-5-5
python -m pipeline.v3.fetch_coherence_map   # whole Math Coherence Map -> sources/coherence_map_full.jsonl
python -m pipeline.v3.graph_school          # short labels (AI) -> sources/school_labels.json
python -m pipeline.v3.draft_university      # university map (AI draft) -> sources/university_graph.json
python -m pipeline.v3.import_curated        # v2 curated questions that pass the v3 checks -> bank/
python -m pipeline.v3.generate_bank         # AI questions, answers computed by sympy, checked -> bank/
python -m pipeline.v3.translate_bank        # de, tr, es (checked in code)
python -m pipeline.v3.build                 # -> graph.json (validates everything)
python -m pipeline.v3.build --check         # CI: validate only
```

Every step is incremental (cached work is skipped). To add a topic area or level: add it to
`pipeline/v3/draft_university.py` (`AREAS`) or the school domain tables in
`pipeline/v3/common.py`, then run the steps again. To regenerate one concept's questions:
`python -m pipeline.v3.generate_bank --force --ids <concept id>`.

## Files

| Path | What |
|---|---|
| `graph.json`, `bank/` | v3: what the app reads |
| `content.json`, `schema.json` | the v2 pack and its JSON Schema: engine benchmark and parity tests |
| `sources/` | pipeline inputs: the expert graph extract, curated questions, translations, audit log (see `sources/README.md`) |
| `SOURCES.md` | credits for the expert graph and every question source, with licences |

Do not change the format without team agreement; update `docs/DECISIONS.md` in the same PR.
