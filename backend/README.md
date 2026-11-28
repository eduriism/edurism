# Backend

Python + FastAPI: reference engine, benchmark, content pipeline, /translate, LLM baseline. See docs/DECISIONS.md and the root README.

## Layout

| Path | What |
|---|---|
| `app/` | The API (FastAPI). `main.py` (app + Lambda `handler`), `config.py` (settings), `content_store.py` (loads `content.json` once), `translator.py` (on-demand translation service), `routes/` |
| `engine/` | Reference diagnosis engine (pure Python, mirrors `frontend/src/engine/`) |
| `pipeline/` | Content tools: answer parser, validator, Bedrock generation. Uses sympy/jsonschema, which never ship in the Lambda |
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
  -d '{"question_id":"entry_rectangle","lang":"tr"}'

pytest
ruff check .
```

The API reads `../content/content.json` by default (or `CONTENT_PATH`, see `.env.example`).

## API

| Endpoint | Answer |
|---|---|
| `GET /health` | `200 {"status":"ok","version":"<GIT_SHA or dev>"}` |
| `POST /translate` `{"question_id","lang"}` | `200 {"question_id","lang","text","key_terms":[{"id","text"}],"translation_status","cached"}` |

`/translate` takes a question id or an entry id. Prepared languages come straight from `content.json` (`cached: true`).
- A regional tag falls back to its base language (`de-AT` → `de`); the response's `lang` is the language served.
- A key term without text in that language is left out (never shown in another language).
- A missing `translation_status` for that language is reported as `machine`.

Errors (the frontend treats them all the same: fall back to the class language): `400` malformed request or bad `lang`
(any request validation error is 400, because `422` means "translation failed validation"), `404` unknown id,
`422` / `429` / `503` from the translator. **On-demand translation isn't wired yet:** an unprepared language returns
`503` until the Bedrock + DynamoDB translator (BUILD_PLAN A6) replaces `get_translator` in `app/translator.py`.

Every request logs one JSON line to stdout: `route` (template, never the raw path), `method`, `status`, `latency_ms`,
and `cached` on `/translate`. Request and response bodies are never logged.
