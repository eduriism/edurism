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

**Open-ended start.** The learner pastes the exercise they got wrong (optionally with their
answer), or says what they struggle with, in any language. `POST /intake` places it on the
concept graph and names the prerequisites that most likely failed; the learner confirms, and
the diagnosis starts there. If it belongs to a step without exercises, or isn't maths, Edurism
says so. The learner can also pick a step on the map themselves.

| Level | Concepts in the graph | Concepts with exercises | Questions |
|---|---|---|---|
| School (K–8, Common Core) | 253 | 209 | 1,659 |
| High school (Common Core) | 143 | 100 | 745 |
| University (calculus, linear algebra, probability & statistics, discrete maths) | 79 | 63 | 442 |

Run `python -m pipeline.v3.build --check` (from `backend/`) for current numbers.

## Not covered yet

- **Answers that aren't a single number:** expressions, multiple choice, proofs, units.
- **Human review:** generated questions are checked by code and a second AI pass; translations are machine translations, labelled "auto-translated". The university map is an AI draft (`review: ai_draft`) until a tutor reviews it.
- **Real learners.** The benchmark uses simulated ones.
- **Not modelled:** two gaps at once, learners weak in both languages, dyscalculia, anxiety, visual impairment.

## How the content is made

- **School map:** the whole **Math Coherence Map** (Learning Commons Knowledge Graph v1.17.0), only its own "builds towards" links. **University map:** drafted with AI per area, checked in code (known ids, no cycles), with bridges into high-school standards.
- **Questions:** AI writes short, text-only templates; **code computes every answer with sympy**; a second AI pass solves each question and must reach the same value; `pipeline/v3/lint.py` rejects long, visual or multi-part items. The v2 curated questions that pass these checks are kept, with their sources.
- **Translations:** German, Turkish and Spanish are prepared and checked in code (same numbers and maths, key terms present, answer not given away); any other language is translated on demand and cached.
- **No AI during a diagnosis.** Only intake (once, before) and translation.
- **Credits:** one `/credits` page in the app; the registry is `sources` in `content/graph.json`. Pipeline: [`content/README.md`](content/README.md).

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

Needs **Node >= 22.12** and **Python 3.11+**. One-time setup:

```bash
cd backend && python3.11 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt && cd ..
cd frontend && npm ci && cd ..
```

Then, from the repo root:

```bash
./dev.sh           # frontend http://localhost:5173 + backend http://127.0.0.1:8000, both auto-reload
./dev.sh --no-ai   # same without AWS: intake is off and the start screen offers the map
```

`dev.sh` uses the AWS profile `edurism` (`~/.aws/credentials`; override with `AWS_PROFILE`) for
Bedrock in `eu-west-1`: `POST /intake` and on-demand translation (cached in memory locally).
It creates `frontend/.env.local` (`VITE_API_BASE_URL=http://127.0.0.1:8000`) if missing.
Rebuilding the content: `content/README.md`.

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
