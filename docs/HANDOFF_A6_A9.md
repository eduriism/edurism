# Handoff: backend parts A6–A9

> **Note (2026-11-28):** the AWS facts in this file (`eu-central-1`, SAM, Amplify, `infra/deploy.sh`) are superseded by `docs/DEPLOY.md` (`eu-west-1`, `infra/deploy.py`, S3 + CloudFront).

For whoever takes over the backend after A1–A5. Paste the prompt below into a new Claude Code session opened in
your clone of the repo, on branch `feat/backend` (or your own branch cut from it).

## State at handoff (Sat 28 Nov, ~14:00)

| Part | State | Verified | Not verified |
|---|---|---|---|
| A1 contracts + seed content | Done | `content/content.json` (21 concepts, 60 questions, 2 entries, 1 repair) passes `python -m pipeline.validate` | All text is `translation_status: "machine"`: no human review recorded yet |
| A2 backend scaffold + CI | Done | `/health` and `/translate` (prepared languages) run locally; tests green | CI has never run on GitHub; Python 3.11 only tested inside the Lambda container |
| A3 AWS foundation (IaC) | Written, **not deployed** | `cfn-lint` + `sam validate --lint` clean; package runs in the `lambda/python:3.11` image (`/health` 200, `/translate` 200) | Every AWS call: nothing has been deployed, Bedrock never called |
| A4 Python engine + benchmark | Done | Leo → `frac_add`, rectangle → `language` on the real content; benchmark (500 learners): root 0.946, lang 0.854, mean 9.5 questions | TS parity: waits for Furkan's F6 (`frontend/scripts/export-traces.ts`) |
| A5 Bedrock content pipeline | Written, **never run against Bedrock** | Full generate → translate → build with a stubbed model passes A1's validator | Real model quality, reject rate, token counts |

Backend suite: 385 passed, 2 skipped (TS parity). `ruff check .` clean.

---

## Prompt

```text
You are taking over the backend of Edurism (hackathon, hard deadline Sun 29 Nov 06:00, code freeze 03:00).
Parts A1–A5 are done and merged on branch feat/backend. Your job is parts A6–A9 from docs/BUILD_PLAN.md.

## Read first, in this order
1. CLAUDE.md: team rules (no AI calls during a diagnosis, every AI output validated in code, no secrets in git,
   plain-language UI, no charity/event names).
2. docs/DECISIONS.md: final decisions + the content data contract. Don't change the content format on your own.
3. docs/BUILD_PLAN.md: sections 0, 1.5 (HTTP API), 2 (A6–A9), 4 (AWS). If it disagrees with DECISIONS.md,
   DECISIONS.md wins.
4. docs/HANDOFF_A6_A9.md (this file's table: what is verified and what isn't).
5. docs/DEPLOY.md: how the stack is built and deployed (steps are tagged [verified locally] / [not verified]).
6. Code you build on:
   - backend/app/translator.py: the Translator protocol and error classes. Today get_translator() returns
     UnavailableTranslator (503). A6 replaces it; the route in app/routes/translate.py doesn't change.
   - backend/pipeline/bedrock.py: converse_structured(prompt, json_schema, *, tool_name, system=None,
     client=None, model_id=None, ...) -> (dict, Usage). Forced-tool Converse, retries, token logging.
     boto3-only. StubBedrockClient and client_error exist for tests.
   - backend/pipeline/translate_content.py: offline translation checks (number multiset per language, $…$ LaTeX
     identical, key-term ids). It imports jsonschema, so it must NOT be imported from the Lambda.
   - backend/engine/ + backend/benchmark/benchmark.py: the reference engine and the simulated learners (A7 reuses them).
   - infra/template.yaml, infra/build.sh, infra/deploy.sh.

## Facts you must respect
- Run everything from backend/ (pytest, ruff check ., python -m ...). Code targets Python 3.11; ruff rules
  E,F,W,I,UP,B,SIM, line-length 100.
- The Lambda package contains ONLY backend/app/ (+ app/_content/content.json + backend/requirements.txt wheels).
  sympy and jsonschema are never in it, and build.sh refuses if they show up. If the Lambda needs
  pipeline/bedrock.py, either extend infra/build.sh to also copy pipeline/__init__.py and pipeline/bedrock.py
  (both boto3-only), or move the helper under app/. Pick one, keep a single copy of the code, and test the
  package in the lambda/python:3.11 container the way DEPLOY.md describes.
- The IAM action for Converse is bedrock:InvokeModel (there is no bedrock:Converse action).
- No network in tests: stub Bedrock (StubBedrockClient / botocore Stubber) and DynamoDB (botocore Stubber or a fake
  table). Never claim something was deployed or that Bedrock was called unless you ran it, and report real numbers only.
- Secrets: only in backend/.env (gitignored) and infra/deploy.env (gitignored). Never commit them.
- frontend/ belongs to Furkan. Read it, don't edit it, except in a PR he reviews.

## Before you start: check the AWS state
Run `aws sts get-caller-identity --profile edurism`. If it fails, AWS isn't set up yet: do the offline parts of
A6 and A7 first, and ask the owner to run DEPLOY.md §0. If it works, check whether the stack exists
(`aws cloudformation describe-stacks --stack-name edurism-api --profile edurism --region eu-central-1`), and get
the ApiUrl from its outputs.

## A6: /translate live (target Sat 23:00)
- Implement a DynamoDB + Bedrock Translator in backend/app/ that satisfies the Translator protocol, and wire it
  into get_translator() when settings.translations_table and settings.bedrock_model_id are set (otherwise keep
  UnavailableTranslator, so local dev without AWS still works).
- Cache key pk = "{id}#{lang}". A hit returns cached: true. On a miss: Bedrock structured output {text, key_terms}
  → validate (numbers in the text identical to the source text's, every key-term id present, $…$ segments identical,
  no answer leaked that wasn't in the source) → one retry → store → return cached: false,
  translation_status "machine". If validation still fails → TranslationRejected (422). Throttled → 429.
  Bedrock unavailable → 503.
- Translate from the English source text. Validation must be boto3-free and stdlib-only, so it runs in the Lambda:
  port the needed checks into app/ (don't import pipeline.translate_content or pipeline.validate there), and share
  test cases with the pipeline tests so the two can't drift.
- Tests (stubbed, no network): cache hit, cache miss → store, validation reject → retry → 422, bad lang 400,
  unknown id 404, throttling 429.
- Done when a new language (e.g. uk) works end to end from the deployed API, and the second call is a cache hit.
  Show both curl outputs.

## A7: LLM baseline (target Sat 23:00)
- backend/benchmark/llm_baseline.py: the same simulated learners (engine.simulate, fixed seeds, 60 learners) and
  the same question bank. The LLM is the diagnoser: each turn it returns structured
  {"action":"ask","question_id","lang"} or {"action":"final","root","language_barrier"}, with at most 12 turns.
  Bedrock by default (reuse converse_structured); OpenRouter via a flag, with OPENROUTER_API_KEY from backend/.env.
- Output backend/benchmark/results/baseline_<model>.json and results/comparison.md: accuracy (root, lang),
  questions asked, LLM calls, input/output tokens, p50/p95 latency, cost. Keep the price table in a config dict
  with the date the prices were checked. Our engine for comparison: results/engine.json (0 LLM calls, runs in
  the browser, €0).
- Report the numbers as they come out. Don't tune the baseline prompt to make it lose.
- Add a --dry-run with a stubbed client, and tests for the turn loop and the parsing of malformed model output.

## A8: production wiring + hardening (S4–S5)
- Amplify hosting on main (DEPLOY.md §8): app root frontend/, amplify.yml at the repo root, VITE_API_BASE_URL set to
  the ApiUrl, the SPA rewrite rule, customHttp.yml with API_ID replaced by the real API id.
- Add the Amplify domain to ALLOWED_ORIGINS in infra/deploy.env, then run infra/build.sh && infra/deploy.sh.
- Budget alarm: deploy infra/budget.yaml (DEPLOY.md). Throttling (10/s, burst 20) and reserved concurrency
  (default 5) are already in the template.
- Update docs/DEPLOY.md: change each step you ran from [not verified] to [verified], and fix any command that
  needed changing. Fill in README "Run locally" / "Deploy" with the exact commands that worked.
- Done when main auto-deploys and the prod URL runs both demo flows.

## A9: freeze support (Sun 01:00–03:00)
- Only if everything else is done: POST /generate-map (syllabus text → draft concept map, validated with the same
  rules as pipeline.validate). Otherwise skip it.
- Tag v0.1-hackatum, confirm prod matches the tag, and record in README which features are live and which are mocked.

## Known open items you inherit
- All content text is translation_status "machine". DECISIONS L2 wants de/en/tr/es human-reviewed: ask a human
  reviewer to check and set "reviewed"/"human". Don't set those statuses yourself.
- 51 of the 60 hand-written questions only have de + en. Once Bedrock works:
  `python -m pipeline.translate_content --handwritten`, then build_content and validate (backend/pipeline/README.md).
- Gap-fill generation for frac_div, lin_eq, func_linear (`python -m pipeline.generate_questions`).
- 17 concepts have no repair path (validator warning). Only frac_add has one, which is enough for the Leo demo.
- Entry and repair texts aren't translated by the pipeline; only questions are.
- TS parity tests skip until Furkan's frontend/scripts/export-traces.ts exists (porting notes: module docstring
  of backend/engine/engine.py).
- No .gitattributes at the repo root (infra/.gitattributes forces LF on *.sh only).

## How to work
One part at a time: restate it, list the files, build it, test it, then tell the owner plainly what works, what is
mocked and what is untested. Small conventional commits. Ask before pushing, merging to main, deploying to
production, or changing CLAUDE.md, docs/DECISIONS.md or the content format.
```
