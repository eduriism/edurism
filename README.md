# Edurism

**Find where learning broke, and whether it's the math or the language.**

When a learner fails an exercise, Edurism finds in about 6–10 questions **which earlier concept their knowledge broke at**, and **whether the real problem is the math or the language** of the exercise. It never gives answers: the learner solves every step. Edurism decides which question to ask next and shows where to start repairing.

For **university students**, for **tutors and teachers**, and for **any number of education charities**: no accounts, works offline, no personal data.

> Status: work in progress for hackaTUM 2026. Submission deadline: **Sun 29 Nov, 06:00.**

## Docs

| Doc | What's in it |
|---|---|
| [`docs/PRODUCT.md`](docs/PRODUCT.md) | The product idea: problem, users, how it works, demo, benchmark, competitors, risks |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | **Final decisions** (product, languages, engine, AI, tech) and the **data contract** for `content/` |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Hackathon plan to Sun 06:00, then the pilot and scale roadmap |
| [`CLAUDE.md`](CLAUDE.md) | Rules for every Claude Code session on this repo |
| [`docs/KICKOFF_PROMPT.md`](docs/KICKOFF_PROMPT.md) | Paste-ready kickoff prompt for Claude Code (main prompt + one block per role) |
| [`docs/BUILD_PLAN.md`](docs/BUILD_PLAN.md) | **Current two-person build plan**: shared contracts, parts A1–A9 (backend + AWS) and F1–F9 (frontend), sync points |

## Repository structure

```
edurism/
├─ frontend/                 React + Vite + TypeScript + Tailwind
│  ├─ src/engine/            TypeScript diagnosis engine (runs in the browser, no AI calls)
│  ├─ src/screens/           onboarding, exercise, question, reflection, result, repair, teacher
│  ├─ src/components/        map view, language picker, math input, …
│  └─ public/content/        copied from /content at build time
├─ backend/                  Python + FastAPI
│  ├─ app/                   API: POST /translate, POST /generate-map (extra), GET /health
│  ├─ engine/                reference engine (engine.py)
│  ├─ benchmark/             benchmark.py, simulated learners, LLM baseline, results
│  ├─ pipeline/              Bedrock generation + sympy validation → writes /content
│  └─ tests/                 parity test (Python vs TypeScript), validation tests
├─ content/                  the shared contract: map, questions, entries, repairs (JSON)
├─ docs/                     product, decisions, roadmap, testing notes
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

## Run locally (filled in as code lands)

```bash
# frontend
cd frontend && npm install && npm run dev

# backend
cd backend && python -m venv .venv && .venv/Scripts/activate   # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt && uvicorn app.main:app --reload
```

Environment variables go in `backend/.env` (never commit it): `AWS_REGION=eu-central-1`, `BEDROCK_MODEL_ID=…`, `OPENROUTER_API_KEY=…`.

## Workflow
One branch per person, PRs into `main`, and `main` always runs. Change the `content/` format only with team agreement, and update `docs/DECISIONS.md` in the same PR.
