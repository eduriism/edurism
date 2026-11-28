# Edurism

**Is it the maths, or the language? Find where learning broke, and grow from there.**

A learner who studies maths in a language they're still learning gets an exercise wrong. Was it the maths, or the words? Edurism finds out. It asks a few short questions (at most 12), some of them **again in the learner's own language**, and separates two causes: **a gap in an earlier concept** or **a language barrier**. If it's the language, it shows the words that blocked them and the learner **retries in the class language**. It never gives answers: the learner solves every step.

For **learners studying in a second language**, for **tutors and teachers**, and for **any number of education charities**: no accounts, works offline once loaded, no personal data.

> Status: hackathon prototype, **v2** (curated content only). Code freeze Sun 29 Nov 03:00, submission 06:00.

## Why the language barrier is the core

Maths tests also measure language, and that can hide what a learner actually knows:

- In North Rhine-Westphalia's grade-10 central maths exam (ZP10, n = 1,495), **German language skill predicted results more strongly than migration background, social status or home language**. Learners with weak German averaged 37.3 points (about grade 5), learners with strong German 50.3 (about grade 3). Gürsoy, Benholz, Renk, Prediger & Büchter (2013), *Deutsch als Zweitsprache* 1, 14–24 ([PDF](https://wwwold.mathematik.tu-dortmund.de/~prediger/veroeff/13-MuM-ZP-DaZ_Guersoy-etal-Webversion.pdf)).
- In PISA 2022, students in Germany with a migration background scored **53 points lower in maths** (448 vs 501), and the language spoken at home is part of the explanation. Lewalter et al. (2023), Waxmann, doi:10.31244/9783830998488 ([summary](https://www.pisa.tum.de/fileadmin/w00bgi/www/Berichtsbaende_und_Zusammenfassungungen/PISA-2022-zusammenfassung.pdf)).
- Language can be separated from the maths: **simplifying only the language of maths items helped English learners** (about 0.16 SD: a small effect, grades 7–8) without changing what was measured. Sato, Rabinowitz, Gallagher & Huang (2010), IES NCEE 2009-4079.
- But **translation alone doesn't raise scores**: dual-language test booklets did not, though students liked them (Abedi et al., 2006, CRESST Technical Report 702). So Edurism uses the home language to **diagnose**, then sends the learner back to the problem **in the class language**.

More sources, and what we must not claim: [`docs/DECISIONS.md`](docs/DECISIONS.md#claims-we-can-defend-in-the-pitch).

## What Edurism covers today

Three topics, always listed as buttons. A learner picks one, or types what they're stuck on: the search matches keywords and synonyms (no AI), **suggests the closest covered topic and asks to confirm** ("Closest topic we cover: … — is this what you need?"). It never starts a topic by itself. Each topic starts from a real problem taken from an openly licensed source.

| Topic | Entry problem | Target standard (Common Core) |
|---|---|---|
| **Conditional probability** | `entry_cond_prob` | HSS-CP.A.3 |
| **Solving linear equations** | `entry_linear_eq` | 8.EE.C.7.b |
| **Area of rectangles** (word problems) | `entry_area_rect` | 3.MD.C.7.b |

Below each topic, the map holds the earlier concepts that **build towards** it in the expert graph (for example, compound probability below conditional probability). The graph extract keeps at most 12 standards per topic. A concept stays in the app only if it has at least 2 sourced questions; when one is dropped, every earlier concept that no longer leads to the topic is dropped with it (links are never invented or rewired), so the shipped map is smaller than the extract. Each concept shows a short label we shortened from the official standard text; the full official statement is shown with its source. Exact counts: [`content/sources/README.md`](content/sources/README.md) (graph) and [`content/sources/QUESTIONS.md`](content/sources/QUESTIONS.md) (questions).

## Not covered yet

- **Any other topic as a starting problem.** Edurism shows a clear **"We don't cover this topic yet"** screen that lists the three covered topics. It never shows random or unrelated sums instead.
- **Earlier concepts as their own topic.** They appear only as steps on the map below a covered topic.
- **Answers that aren't a single number:** algebraic expressions, multiple choice, proofs, answers with units. Answers are integers, decimals or fractions.
- **Worked examples and multi-step repair paths.** The v1 repair paths were AI-written and were removed. In v2 a maths root gets the official standard statement for that concept, one practice question from it, and then the retry. Worked examples from curated, licensed sources are planned.
- **Human-reviewed translations.** English is the source language; every other language is machine-translated and marked as such.
- **Deep gaps.** The map is a slice of the expert graph (at most 12 standards per topic); a gap deeper than that shows up as the lowest concept on the map.
- **University topics.** v2 topics are school level (grades 3–8 and high-school probability); university topics such as derivatives are not covered yet.
- **Real learners.** No study with real learners yet; the benchmark uses simulated ones.
- **Not modelled:** two gaps at once (one per run), learners weak in both languages, dyscalculia, anxiety, visual impairment.

## How the content is made (curated, not generated)

- **The map** comes from an expert graph: the **Math Coherence Map** by Student Achievement Partners, via the **Learning Commons Knowledge Graph v1.17.0** (progressions CC0, graph export CC BY 4.0; standards text: Common Core State Standards, CC BY 4.0 via Common Good Learning Tools). Only its directional "builds towards" links become prerequisites; we never add a link that isn't in the data. Extraction: `backend/scripts/extract_graph.py`, described in `content/sources/README.md`.
- **Questions and entry problems** come only from cited, openly licensed sources (CC0, CC BY, CC BY-SA, MIT, US public domain; nothing NC or ND). The wording is kept as in the source; any change is marked `adapted` with a note. Answers come from the source's answer key, or are computed and verified in code. Every item carries a `source` object (name, URL, licence) in `content/content.json`. Sources used: Illustrative Mathematics curricula (CC BY 4.0) and the GSM8K dataset (MIT). Items are aligned to standards during curation; a few alignments are ours and are listed in `content/sources/QUESTIONS.md`.
- **Credits:** [`content/SOURCES.md`](content/SOURCES.md) (graph and source credits, allowed licences) and [`content/sources/QUESTIONS.md`](content/sources/QUESTIONS.md) (every item, with its source and licence).

## AI only translates (checked in code)

Edurism uses AI for **one job: translating curated text** into other languages. It doesn't write questions, answers, explanations or the map.

- **Before the demo:** German, Turkish and Spanish versions of everything a learner reads (questions, entry problems, key terms, concept names and statements, topic titles) are made with Amazon Bedrock (Claude Haiku, `eu-west-1`) and marked `machine`.
- **On demand:** any other language is translated once by `POST /translate` and cached.
- **Always labelled:** every machine translation, shipped or on demand, shows "auto-translated" in the app. No person has reviewed them yet.
- **Every translation is checked in code before it is used:** the same numbers as the source, identical `$…$` maths, the same key-term ids with each term present in the text, and the answer never comes from the model. A translation that fails a check is retried once, then rejected, and the app keeps the class language.
- **No AI during a diagnosis.** Choosing the next question is a Bayesian engine in the browser.

## Live demo

**URL:** `TBD-at-freeze` (the CloudFront URL, filled in at the code freeze, see [`docs/FREEZE.md`](docs/FREEZE.md))

- `?demo=1` starts demo mode: fixed seed, English as the thinking language, German as the class language.
- `/teacher` opens the teacher view.

## What is live vs. mocked

As of v2. "In the browser" means no server and no AI call is involved.

| Part | What actually runs | Where in the code |
|---|---|---|
| **Diagnosis** | **Real.** Bayesian engine in the browser (TypeScript): next question by maximum expected information gain, stops at 90% confidence or 12 questions. No AI call during a diagnosis. | `frontend/src/engine/engine.ts` |
| Plan B engine | Off by default. `?engine=mock` switches to a scripted walk down the map (emergencies only). | `frontend/src/engine/mock.ts`, `index.ts` |
| **Topic choice** | **Real**, in the browser: the three covered topics are always listed; search (keyword and synonym matching, no AI) suggests the closest one and asks to confirm, never starts by itself. Anything else gets the "We don't cover this topic yet" screen. | `frontend/src/pages/` |
| Answers, result map, blocking words, retry | **Real**, in the browser, from static content. The result map marks each concept from the learner's own answers: green ✓ = answered right, red ✗ = answered wrong, grey = not asked. The next step (the diagnosed gap) is marked separately, and a language badge shows where a question was wrong in the class language but right in the learner's language. Colour is never the only signal. The retry is graded against the original problem's answer. | `frontend/src/pages/` |
| **Content** | **Static file, curated.** Concepts and links from the Math Coherence Map; questions and entry problems from openly licensed sources, each with a `source` object. **No AI-written maths.** English is the source text (`human`); German, Turkish and Spanish are machine translations, checked in code, marked `machine` and labelled "auto-translated" (none human-reviewed yet). | `content/content.json`, `content/sources/` |
| Entry problems | **One sourced problem per covered topic.** | `content/content.json` (`entries`) |
| Gap step (maths root) | **Real:** the official standard statement for the gap concept (credited, "auto-translated" where machine-translated, English original one click away), then one new practice question from that concept, then the retry. No worked examples (`repairs` is empty in v2). | `frontend/src/pages/` |
| **On-demand translation** (any other language) | **Live AI when the API is deployed:** `POST /translate` → Bedrock (Claude Haiku) → automatic checks → DynamoDB cache, so each item and language is paid for once. Labelled "auto-translated". Any error → the app quietly keeps the class language. Called only after onboarding, never during a diagnosis. **Status at the freeze:** live (API redeployed from `main` on 28 Nov; smoke check passed). | `backend/app/`, `frontend/src/api/translate.ts` |
| App interface text | English, German, Turkish, Spanish. Other thinking languages see the interface in English (the exercises themselves are translated on demand when the API is live). | `frontend/src/i18n/` |
| **Teacher view** | **Simulated.** A made-up class, generated in the browser from a fixed seed with the real engine, labelled "Sample data". No real learner data exists anywhere. | `frontend/src/teacher/simulateClass.ts` |
| Demo mode | `?demo=1`: fixed seed and pre-filled languages, so the pitch runs the same way every time. Shows a "Demo mode" label. | `frontend/src/demo/` |
| Benchmark | **Simulated learners**: they test the search, not the teaching. Measured on the v2 content pack (see below). | `backend/benchmark/` |
| Concept map from a syllabus | **Not built** (cut; in v2 the map comes from the expert graph, never from AI). | |
| Accounts, stored learner data | **None.** The session lives in the browser tab; the server only caches translations (item id, language, text). | |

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

Our engine against an LLM that does the diagnosis itself (Claude Haiku on Bedrock), on the same 20 simulated learners and questions: accuracy, questions asked, LLM calls, tokens, latency and cost. Results and method:
[`backend/benchmark/results/comparison.md`](backend/benchmark/results/comparison.md).

| v2 content, 20 simulated learners | Edurism engine | LLM diagnoser |
|---|---|---|
| Root concept and language barrier both correct | 90% | 35% |
| Root concept correct | 95% | 55% |
| LLM calls per diagnosis | 0 | 12.35 |
| Time per diagnosis (p50) | about 35 ms of compute | 13.8 s |
| Cost per diagnosis | USD 0 | about USD 0.0023 |

**Measured on the v2 content pack** (24 concepts, 68 sourced questions, 3 entries). With n = 20 the intervals are wide (both correct: engine 69.9-97.2%, LLM 18.1-56.7%; see the results file). On 500 simulated learners (v2 content, `backend/benchmark/results/engine.json`) the engine gets both right 85.4% of the time with 9.2 questions on average. Simulated learners test the search, not the teaching. The v1 results are kept for history in `backend/benchmark/results/v1/`.

## Docs

| Doc | What's in it |
|---|---|
| [`docs/PRODUCT.md`](docs/PRODUCT.md) | The product idea: problem, users, how it works, demo, benchmark, competitors, risks |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | **Final decisions** (product, languages, engine, AI, tech) and the **data contract** for `content/` |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Hackathon plan to Sun 06:00, then the pilot and scale roadmap |
| [`docs/BUILD_PLAN.md`](docs/BUILD_PLAN.md) | Two-person build plan: shared contracts, parts A1–A9 (backend + AWS) and F1–F9 (frontend), sync points |
| [`docs/DEPLOY.md`](docs/DEPLOY.md) | How to deploy to AWS |
| [`docs/FREEZE.md`](docs/FREEZE.md) | Code freeze checklist: merge, test, deploy, smoke test, tag, rollback |
| [`content/SOURCES.md`](content/SOURCES.md) | Credits: the expert graph and every question source, with licences |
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
│  ├─ pipeline/              translation (Bedrock) + validation (schema, sources, sympy) → writes /content
│  ├─ scripts/               extract_graph.py: concepts and links from the expert graph
│  └─ tests/                 parity test (Python vs TypeScript), validation tests
├─ content/                  the shared contract: map, questions, entries (JSON), SOURCES.md (credits)
│  └─ sources/               curated inputs: graph.json, questions.json, their READMEs and item list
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
| C: Backend and cloud | FastAPI, content pipeline (curated sources, Bedrock translation, validation), `/translate`, AWS deployment | |

## Workflow
One branch per person, PRs into `main`, and `main` always runs. Change the `content/` format only with team agreement, and update `docs/DECISIONS.md` in the same PR.
