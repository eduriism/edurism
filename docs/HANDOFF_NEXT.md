# Handoff: state after the v2 integration (Sun 29 Nov, before the 03:00 freeze)

Read this first, then `docs/FREEZE.md`. Background and binding rules: `CLAUDE.md`, `docs/DECISIONS.md`,
`docs/V2_CONTRACT.md`. `docs/HANDOFF_V2.md` describes the state *before* this session; where they disagree, this
file is newer.

## Live now
| What | Where | Commit |
|---|---|---|
| Website (new redesign on v2 content) | https://d2h3fdsl95u9lj.cloudfront.net | `7ec48fa` (main) |
| API (`/health`, `/translate`) | https://sfl0vm03ac.execute-api.eu-west-1.amazonaws.com | `179aa0f` |

The API code is identical in `179aa0f` and `main`; only frontend files changed after it. `infra/smoke.py` passes
(web and API serve the same v2 content; `content/sources/` is not published).

## What landed on `main` tonight
- **Backend review fixes** (two independent reviews, then fixed):
  - `/translate` translates and caches by base language only, so a crafted tag can't plant text for everyone.
  - Stricter translation checks, and a fairer key-term match for inflecting languages (ru, ar, sq, ro…).
  - Rejected translations are cached for 6 h (DynamoDB TTL on `expires_at`).
  - A deadline-aware retry, and its own throttle of 5 rps / burst 10 on `POST /translate`.
  - `TRANSLATION_VERSION` in the live cache hash, and `deploy.py translate-off` / `translate-on`.
  - Answer parsing rejects "1 1/2" and "1,200" as unreadable, identically in Python and TS.
  - The engines agree when the class language has no text, and there is a new `unknown` outcome when no question
    could be asked.
  - Stricter `pipeline.validate`.
  - Details: commits `69432dd..9216d97`.
- **Frontend redesign on v2** (teammate's `5ea1f7f`, ported):
  - Landing (always English), then `/start`: the two language questions first, then free text.
  - The free text is matched by **local topic search**: it suggests, never auto-starts, and says "We don't cover
    this topic yet". There is **no `/intake` endpoint** (recorded in DECISIONS, P6 and the changelog).
  - Retry graded against `entry.answer`.
  - Gap step: official statement, then one new practice question, then the retry.
  - Green/red/grey map with a language badge.
  - "auto-translated" on all machine text, plus per-item source credits including the source's © notice.
  - Class-language picker limited to prepared languages.
  - The "class view" strip is gone from the landing; `/teacher` still works by URL.

## Checks on `main`
- Backend `pytest`: 940 passed, 0 skipped. The TS↔Python parity tests ran; they need `frontend/node_modules`.
- Backend: ruff clean, and `python -m pipeline.validate ../content/content.json` OK.
- Frontend: vitest 319 passed; typecheck, build and prettier clean; lint 0 errors (7 old warnings).

## Still to do (in order)
1. **Cache warm-up: done** for `uk,ar,ru,pl,ro,fa,ps,ku,ti,so,sq,fr,it` against the current API.
   - Result: 880 of 923 cached, pass 2 all cached, `smoke: OK`.
   - 43 were rejected by the checks; those items show the class language. Most are Tigrinya (ti), plus the
     two-way-table item `ccss_hss_cp_a_3_3` in 12 languages.
   - A redeploy without a `TRANSLATION_VERSION` change keeps the cache.
   - Re-run only after changing the prompts or checks:
     `python infra/smoke.py --skip-checks --warm uk,ar --passes 2`
2. **Browser demo flows** (`docs/FREEZE.md` §5) on laptop and phone, in a private window. They were never clicked
   through in a real browser; only automated flow tests over the real content ran.
3. **Freeze tag** (§6): redeploy the API from `main` first so `/health` reports the tagged commit
   (`python infra/deploy.py api`, then `python infra/smoke.py --expect-sha "$(git rev-parse HEAD)"`).
   Then tag `v0.1-hackatum` on that commit and push the tag.
4. **Pitch:** re-record the demo videos on v2; "about ten questions" → "at most 12, usually about 9".

## Known open items (deliberately not done)
- **Stop rule:** stop earlier when the root is certain but the language can't be told apart (78 of 500 benchmark
  runs would stop sooner). This is a spec change for both engines plus the benchmark: a team decision.
- **Fraction hint:** "Give your answer as a fraction" for `answer_type: fraction` items (UI).
- **`ccss_3_md_c_7_a_1`** (answer 90) is ambiguous without its picture. It is listed in
  `content/sources/QUESTIONS.md`; replace it with another sourced item after the freeze, and don't write one.

## Environment notes
- **macOS checkout:** venv at `backend/.venv/bin/python`.
- **Config:** `infra/deploy.env` is gitignored. It needs `AWS_PROFILE=edurism`, `AWS_REGION=eu-west-1`,
  `BEDROCK_MODEL_ID=eu.anthropic.claude-haiku-5-5`, `ALLOWED_ORIGINS=http://localhost:5173` and
  `RESERVED_CONCURRENCY=10`. The live cap is 10; don't deploy with 5.
- **Kill switch:** `python infra/deploy.py kill`, undone with `deploy.py api`. To stop only Bedrock spend and keep
  `/health` and the prepared languages, use `deploy.py translate-off`.
- **Old branches:** `fix/backend-review`, `integrate/frontend-v2`, `fix/landing-*` and
  `docs/translate-status-live` are all merged into `main`. The worktree `../edurism-wt/frontend-v2` can be removed
  with `git worktree remove`.
