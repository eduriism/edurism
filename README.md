# Edurism

**Find where learning broke, and whether it's the math or the language.**

When a learner fails an exercise, Edurism finds in about 6–10 questions **which earlier concept their knowledge broke at**, and **whether the real problem is the math or the language** of the exercise. It never gives answers: the learner solves every step. Edurism decides which question to ask next and shows where to start repairing.

For **university students**, for **tutors and teachers**, and for **any number of education charities**: no accounts, works offline once loaded, no personal data.

> Status: hackathon prototype. Code freeze Sun 29 Nov 03:00, submission 06:00.

## Live demo

**URL:** `TBD-at-freeze` (the CloudFront URL, filled in at the code freeze, see [`docs/FREEZE.md`](docs/FREEZE.md))

- `?demo=1` starts demo mode: fixed seed, English as the thinking language, German as the class language.
- `/teacher` opens the teacher view.

## What is live vs. mocked

Checked against the code. "In the browser" means no server and no AI call is involved.

| Part | What actually runs | Where in the code |
|---|---|---|
| **Diagnosis** | **Real.** Bayesian engine in the browser (TypeScript): next question by maximum expected information gain, stops at 90% confidence or 12 questions. No AI call during a diagnosis. | `frontend/src/engine/engine.ts` |
| Plan B engine | Off by default. `?engine=mock` switches to a scripted walk down the map (emergencies only). | `frontend/src/engine/mock.ts`, `index.ts` |
| Answers, result map, repair path, blocking words, retry | **Real**, in the browser, from static content. | `frontend/src/pages/` |
| **Content** (21 concepts, 68 questions, 2 entry exercises) | **Static file**, made before the demo: hand-written demo questions plus questions and translations generated offline with Amazon Bedrock, each one checked in code (JSON schema, sympy for answers, same numbers in every language). Prepared languages: German, English, Turkish, Spanish (Leo's derivative entry: German and English only). **No text is human-reviewed yet**: every language version is marked `machine`. | `content/content.json`, `backend/pipeline/` |
| Entry exercises | **Fixed demo scenarios** (Leo's derivative, the rectangle word problem). The "failed attempt" shown is the first known mistake stored for that concept, not something a learner typed. | `frontend/src/pages/Exercise.tsx` |
| Repair paths | Only **Adding fractions** (the Leo demo) has one. Any other root says there is no repair path yet and goes to the retry. | `content/content.json` (`repairs`), `frontend/src/pages/Repair.tsx` |
| **On-demand translation** (any other language) | **Live AI when the API is deployed:** `POST /translate` → Bedrock (Claude Haiku) → automatic checks → DynamoDB cache, so each question and language is paid for once. Labelled "auto-translated". Any error → the app quietly keeps the class language. Called only after onboarding, never during a diagnosis. **Status at the freeze:** *(fill in: live / off)* | `backend/app/`, `frontend/src/api/translate.ts` |
| App interface text | English, German, Turkish, Spanish. Other thinking languages see the interface in English (the exercises themselves are translated). | `frontend/src/i18n/` |
| **Teacher view** | **Simulated.** A made-up class of 24 learners, generated in the browser from a fixed seed with the real engine, labelled "Sample data". No real learner data exists anywhere. | `frontend/src/teacher/simulateClass.ts` |
| Demo mode | `?demo=1`: fixed seed and pre-filled languages, so the pitch runs the same way every time. Shows a "Demo mode" label. | `frontend/src/demo/` |
| Benchmark | **Simulated learners**: they test the search, not the teaching. | `backend/benchmark/` |
| Concept map from a syllabus | **Not built** (cut). | |
| Accounts, stored learner data | **None.** The session lives in the browser tab; the server only caches translations (question id, language, text). | |

## Run locally

Needs **Node >= 22.12** and **Python 3.11+**.

```bash
# frontend: http://localhost:5173 (works on its own, without the backend)
cd frontend && npm ci && npm run dev

# backend: http://localhost:8000 (optional)
cd backend && python -m venv .venv && .venv/Scripts/activate   # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt && uvicorn app.main:app --reload
```

To use the local backend from the frontend, put `VITE_API_BASE_URL=http://localhost:8000` in `frontend/.env.local`.
Without Bedrock settings in `backend/.env` (copy `backend/.env.example`; never commit it) the API answers the
prepared languages only, and the app falls back to the class language for any other.

Tests: `cd backend && ruff check . && pytest`; `cd frontend && npm run lint && npm run typecheck && npm test && npm run build`.

## Deploy

AWS, region `eu-west-1`: the API on Lambda + HTTP API (DynamoDB translation cache, Bedrock), the frontend on
S3 + CloudFront. Deploy with `python infra/deploy.py all`, then check it with `python infra/smoke.py`.
Step by step: [`docs/DEPLOY.md`](docs/DEPLOY.md). Code freeze steps: [`docs/FREEZE.md`](docs/FREEZE.md).

## Benchmark

Our engine against an LLM that does the diagnosis itself, on the same simulated learners and questions: accuracy,
questions asked, LLM calls, tokens, latency and cost. Results:
[`backend/benchmark/results/comparison.md`](backend/benchmark/results/comparison.md).
Simulated learners test the search, not the teaching.

## Docs

| Doc | What's in it |
|---|---|
| [`docs/PRODUCT.md`](docs/PRODUCT.md) | The product idea: problem, users, how it works, demo, benchmark, competitors, risks |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | **Final decisions** (product, languages, engine, AI, tech) and the **data contract** for `content/` |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Hackathon plan to Sun 06:00, then the pilot and scale roadmap |
| [`docs/BUILD_PLAN.md`](docs/BUILD_PLAN.md) | Two-person build plan: shared contracts, parts A1–A9 (backend + AWS) and F1–F9 (frontend), sync points |
| [`docs/DEPLOY.md`](docs/DEPLOY.md) | How to deploy to AWS |
| [`docs/FREEZE.md`](docs/FREEZE.md) | Code freeze checklist: merge, test, deploy, smoke test, tag, rollback |
| [`CLAUDE.md`](CLAUDE.md) | Rules for every Claude Code session on this repo |
| [`docs/KICKOFF_PROMPT.md`](docs/KICKOFF_PROMPT.md) | Paste-ready kickoff prompt for Claude Code (main prompt + one block per role) |

## Repository structure

```
edurism/
├─ frontend/                 React + Vite + TypeScript + Tailwind
│  ├─ src/engine/            TypeScript diagnosis engine (runs in the browser, no AI calls)
│  ├─ src/pages/             onboarding, exercise, diagnosis, reflection, result, repair, words, retry, teacher
│  ├─ src/components/        map view, language picker, math input, …
│  └─ public/content/        copied from /content at build time
├─ backend/                  Python + FastAPI
│  ├─ app/                   API: POST /translate, GET /health
│  ├─ engine/                reference engine (engine.py)
│  ├─ benchmark/             simulated learners, LLM baseline, results
│  ├─ pipeline/              Bedrock generation + sympy validation → writes /content
│  └─ tests/                 parity test (Python vs TypeScript), validation tests
├─ content/                  the shared contract: map, questions, entries, repairs (JSON)
├─ infra/                    deploy and smoke-test scripts
├─ docs/                     product, decisions, roadmap, deploy, freeze
├─ CLAUDE.md
└─ README.md
```

## Roles

**Right now (two people):** Aditya owns backend, content pipeline and AWS (`feat/backend`); Furkan owns the frontend and the TypeScript engine (`feat/frontend`). See [`docs/BUILD_PLAN.md`](docs/BUILD_PLAN.md). The full-team roles below apply once everyone is here.

| Role | Owns | Name |
|---|---|---|
| Pedagogy lead (tutor) | Concept map, content review, repair paths, pitch | |
| A: Engine | TS engine, Python parity test, benchmark, LLM baseline | |
| B: Frontend | Screens, map visual, language picker, RTL, teacher view | |
| C: Backend and cloud | FastAPI, content pipeline (Bedrock + sympy), `/translate`, AWS deployment | |

## Workflow
One branch per person, PRs into `main`, and `main` always runs. Change the `content/` format only with team agreement, and update `docs/DECISIONS.md` in the same PR.
