# Backend

Python + FastAPI: reference engine, benchmark, content pipeline, `/translate`, `/intake`, LLM baseline. See docs/DECISIONS.md and the root README.

## Layout

| Path | What |
|---|---|
| `app/` | The API (FastAPI). `main.py` (app + Lambda `handler`), `config.py` (settings), `content_store.py` / `graph_store.py` (content), `translator.py` + `live_translator.py` (on-demand translation), `intake.py` (placing a problem on the graph), `routes/` |
| `engine/` | Reference diagnosis engine (pure Python, mirrors `frontend/src/engine/`) |
| `benchmark/` | Simulated learners, the LLM baseline and results (`benchmark/results/comparison.md`) |
| `pipeline/` | Content tools: answer parser, validator, Bedrock generation; `v3/` builds `content/graph.json` and `content/bank/`. Uses sympy/jsonschema, which never ship in the Lambda |
| `scripts/` | `extract_graph.py`, `bedrock_smoke.py` |
| `tests/` | pytest. API tests are `test_app_*.py` and use `tests/fixtures/app_content.json`, so they pass without the real content |

`requirements.txt` holds the runtime (Lambda) dependencies only; `requirements-dev.txt` adds tests, lint, the dev server and the pipeline tools.

## Run locally

Python 3.11+ (CI and Lambda use 3.11). From `backend/`:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
cp .env.example .env               # optional: every default works locally

uvicorn app.main:app --reload      # http://127.0.0.1:8000
curl http://127.0.0.1:8000/health  # {"status":"ok","version":"dev"}
curl -X POST http://127.0.0.1:8000/translate -H "content-type: application/json" \
  -d '{"question_id":"ccss_6_ns_a_1__g1","lang":"tr"}'

pytest
ruff check .
```

The API reads `../content/content.json` and the v3 `graph.json` next to it (or `CONTENT_PATH` / `GRAPH_PATH`, see `.env.example`).

## API

| Endpoint | Answer |
|---|---|
| `GET /health` | `200 {"status":"ok","version":"<GIT_SHA or dev>"}` |
| `POST /translate` `{"question_id","lang"}` | `200 {"question_id","lang","text","key_terms":[{"id","text"}],"translation_status","cached"}` |
| `POST /intake` `{"text","answer"?,"level"?}` | `200 {"status","concept_id","area_id","level","confidence","suspects","alternatives"}`; `503` when Bedrock isn't configured or `INTAKE_ENABLED=false`. The text is never logged |

`/translate` takes a question id or an entry id (`entry__<question id>`). Prepared languages come straight from the content (`cached: true`).
- A regional tag falls back to its base language (`de-AT` → `de`); the response's `lang` is the language served.
- A key term without text in that language is left out (never shown in another language).
- A missing `translation_status` for that language is reported as `machine`.
- Any other language is translated once by Bedrock, checked in code (same numbers and maths, key terms present, answer not given away) and cached in DynamoDB. Without `TRANSLATIONS_TABLE` and `BEDROCK_MODEL_ID` (or with `TRANSLATE_ENABLED=false`) it returns `503`; locally `dev.sh` uses an in-memory cache.

Errors (the frontend treats them all the same: fall back to the class language): `400` malformed request or bad `lang`
(any request validation error is 400, because `422` means "translation failed validation"), `404` unknown id,
`422` / `429` / `503` from the translator.

Every request logs one JSON line to stdout: `route` (template, never the raw path), `method`, `status`, `latency_ms`,
and `cached` on `/translate`. Request and response bodies are never logged.
