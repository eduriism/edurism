# Code freeze checklist (Sun 29 Nov, 03:00)

The freeze is a checklist, not improvisation. Work top to bottom; tick each box in the team chat as you go.
If a step fails and can't be fixed in 10 minutes, use the fallback written next to it: the demo must run
at 03:00 even if a feature is switched off.

**Who:** **Aditya** = backend + AWS (merges A6–A9, deploys, smoke, tag). **Furkan** = frontend (frontend checks,
both demo flows in the browser, backup video). Both watch the clock; anything not done by 02:45 is cut.

**Facts this relies on** (see `docs/DEPLOY.md` for the details):
- AWS region **`eu-west-1`** only; every resource name starts with `team14-`. CloudFormation/SAM and Amplify are
  denied in the event account, so `infra/deploy.py` (boto3) deploys the API to Lambda + HTTP API and the frontend
  to S3 + CloudFront, and writes `infra/.build/outputs.json` (`api_url`, `web_url`, ...).
- Bedrock model: `eu.anthropic.claude-haiku-5-5`.
- The frontend works fully without the backend. Any `/translate` error falls back quietly to the class language.
- Tools: Python 3.11+, Git Bash, AWS CLI v2, **Node >= 22.12** (Vite and Vitest need it; check with `node -v`).

Set this once per terminal (use the profile name from `docs/DEPLOY.md`):

```bash
export AWS_PROFILE=edurism AWS_REGION=eu-west-1
aws sts get-caller-identity          # must print the event account; refresh credentials if expired
```

---

## 1. Merge into `main` (01:00–02:00, Aditya; Furkan reviews)

`main` must run after **every** merge, not just at the end. Merge in this order:

| # | Branch | Why this position |
|---|---|---|
| 0 | Furkan's open frontend PR(s), if any | Frontend first, so the deploy builds the final UI |
| 1 | `feat/a6-live` | Live `/translate` (DynamoDB cache + Bedrock) changes `backend/app/`; the deploy must package it |
| 2 | `feat/a7-baseline` | Benchmark only (`backend/benchmark/`), independent of the API |
| 3 | `feat/a8-deploy` | `infra/deploy.py` + `docs/DEPLOY.md`; packages the backend that now contains A6 |
| 4 | `feat/a9-freeze` | This checklist, `infra/smoke.py`, README, docs consistency |

For each branch:

```bash
git checkout main && git pull
gh pr create --base main --head <branch> --fill     # or open the PR in the browser
# Furkan: read it, run it, approve (15 minutes max)
gh pr merge <branch> --merge
git checkout main && git pull
```

After each merge run the backend checks (section 2, backend part). On a conflict: merge `main` into the branch,
keep both sides' intent, re-run section 2, then merge. **Fallback:** if A6 or A7 isn't green by 02:00, leave it
out (the frontend falls back to the class language; the benchmark section of the README then says "not run").

## 2. Full test runs on `main` (02:00–02:15)

Frontend first. The backend's TS parity test needs `tsx` in `frontend/node_modules/.bin`, but `tsx` is not a
frontend devDependency yet (Furkan: `npm i -D tsx`). Until it is, the 2 parity tests skip; that is known and
not a freeze blocker.

**Furkan, frontend** (Node >= 22.12):

```bash
cd frontend
npm ci
npm run lint && npm run typecheck && npm test && npm run build
cd ..
```

**Aditya, backend** (Python 3.11+):

```bash
cd backend
.venv/Scripts/activate                                # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
ruff check . ../infra/smoke.py ../infra/deploy.py
pytest                                                # expect 0 failed (2 parity skips until tsx is added)
python -m pipeline.validate ../content/content.json   # content still valid
cd ..
```

- [ ] frontend lint, typecheck, test, build green
- [ ] backend ruff clean, pytest green (parity ran, or skipped only because `tsx` isn't installed)
- [ ] `git status` clean on `main` (nothing uncommitted gets deployed)

## 3. Fill in the live URL, then deploy (02:15–02:30, Aditya)

The CloudFront URL is fixed once A8 has created the distribution, so put it in the README **before** the final
deploy. That way the deployed commit is the one we tag.

Easiest: do it on `feat/a9-freeze` before merging it (section 1, #4). Otherwise use a tiny PR:

```bash
cat infra/.build/outputs.json                         # web_url from A8's earlier deploy
git checkout -b docs/live-url main
# README.md: "Live demo": replace `TBD-at-freeze` with web_url;
#            "What is live vs. mocked": fill "Status at the freeze" (live / off, and the number of 422s)
git commit -am "docs(readme): live demo URL and status for v0.1-hackatum"
git push -u origin docs/live-url && gh pr create --base main --fill && gh pr merge --merge
git checkout main && git pull
```

Then deploy exactly that commit:

```bash
git status                                            # must be clean
git rev-parse HEAD                                    # note it: FREEZE_SHA
python infra/deploy.py all                            # API (Lambda + HTTP API) and web (S3 + CloudFront)
cat infra/.build/outputs.json
```

- [ ] `deploy.py all` finished without errors
- [ ] `outputs.json` has `api_url` and `web_url`

**Fallback:** if the API deploy fails, deploy only the web part (see `docs/DEPLOY.md`) and switch translation
off (section 7). The demo still runs: prepared languages, the diagnosis and both outcomes are all in the browser.

## 4. Smoke test and warm the demo languages (02:30–02:45, Aditya)

`infra/smoke.py` reads both URLs from `infra/.build/outputs.json` and needs no AWS credentials.

```bash
python infra/smoke.py --expect-sha "$(git rev-parse HEAD)"
```

Expect every line `[PASS]` and `smoke: OK`: `/health` reports `version == FREEZE_SHA`, a prepared translation,
the CORS preflight from the CloudFront origin, `400` for a bad language code, `404` for an unknown id, and the
web root, a deep path (`/teacher`, SPA fallback) and `/content/content.json`.

Warm the cache for the demo's unprepared languages (Ukrainian, Arabic), so nothing waits on Bedrock in the pitch:

```bash
python infra/smoke.py --skip-checks --warm uk,ar --passes 2
```

That is 140 requests per pass (68 questions + 2 entries, times 2 languages), at most 2 in flight; `429` is retried
with backoff. Pass 1 calls Bedrock (`cached false`); **pass 2 must be all `cached true`** (the script fails if
not). A `422` row means that text failed the automatic checks: the app shows it in the class language instead.
Write the number of `422`s down for the README status column; it is not a blocker.

- [ ] smoke: OK with `--expect-sha`
- [ ] warm pass 2: every ok row cached
- [ ] `/health` `version` == `FREEZE_SHA` (the smoke line says "matches --expect-sha")

## 5. Both demo flows on the real URL (02:30–02:50, Furkan, in parallel with 4)

Open `web_url` on a laptop **and** a phone, in a private window (empty storage):

- [ ] `web_url/?demo=1`: Leo's derivative → diagnosis → root *Adding fractions* → repair path → retry
- [ ] `web_url/?demo=1`: rectangle word problem → language outcome → blocking words → retry in German
- [ ] think language Ukrainian, class German: text marked "auto-translated" appears (after warm-up)
- [ ] think language Arabic: text is right-to-left, math stays left-to-right
- [ ] `web_url/teacher`: loads directly (deep link) and shows the "Sample data" label
- [ ] With the API switched off (or DevTools offline after load), the diagnosis still works

## 6. Tag (02:50–03:00, Aditya)

Only once sections 4 and 5 are green, and only the commit that `/health` reports:

```bash
git checkout main && git pull
test "$(git rev-parse HEAD)" = "<FREEZE_SHA>" && echo same   # must print "same"
git tag -a v0.1-hackatum -m "Code freeze: deployed build" <FREEZE_SHA>
git push origin v0.1-hackatum
```

- [ ] tag `v0.1-hackatum` on `FREEZE_SHA`, pushed
- [ ] **No commits to `main` after 03:00** except docs that don't change the deployed app (submission links,
  backup video link). Anything else needs both of you to agree, plus sections 2–4 again and a new tag.

## 7. Rollback and kill switch

**Kill switch for the API (stops all Bedrock spend at once).** The frontend keeps working without the backend:
every `/translate` error falls back quietly to the class language, and translations already loaded stay in the
browser.

```bash
backend/.venv/Scripts/python infra/deploy.py kill   # reserved concurrency 0 on team14-edurism-api
# undo (back to the normal cap of 10):
backend/.venv/Scripts/python infra/deploy.py api
```

Never use `RESERVED_CONCURRENCY=0` in `deploy.env` for this: 0 there means *no cap*.

**Bad web deploy:** check out the last good commit (or the tag) and redeploy the frontend:

```bash
git checkout v0.1-hackatum        # or the last good commit
python infra/deploy.py all        # or only the web part, see docs/DEPLOY.md
git checkout main
```

**Bad API deploy:** same as above, or use the kill switch and present without on-demand translation. Say so
honestly in the pitch: "prepared languages are shipped; other languages are translated once on demand when the
API is on".

## 8. After the freeze (03:00–06:00)

| When | Who | What |
|---|---|---|
| 03:00–03:30 | Both | Backup video of both outcomes from `web_url/?demo=1` |
| 04:00–05:15 | Both | Pitch rehearsal, 3 runs each with a timer |
| 05:30 | Both | Submit (repo link, tag `v0.1-hackatum`, live URL, video) |
| After the event | Aditya | Kill switch on, then tear down per `docs/DEPLOY.md` (unless we continue) |
