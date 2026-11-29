# Edurism

**Is it the maths, or the language? Find where learning broke, and grow from there.**

A learner who studies maths in a language they're still learning gets an exercise wrong. Was it the maths, or the words? Edurism finds out. It asks a few short questions (at most 12), some of them **again in the learner's own language**, and separates two causes: **a gap in an earlier concept** or **a language barrier**. If it's the language, it shows the words that blocked them and the learner **retries in the class language**. It never gives answers: the learner solves every step.

For **learners studying in a second language**, for **tutors and teachers**, and for **any number of education charities**: no accounts, no personal data, and the diagnosis itself runs in the browser.

> Status: working prototype, built at hackaTUM 2026 (Munich). Live demo below.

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
| School (K–8, Common Core) | 216 | 174 | 1,006 |
| High school (Common Core) | 121 | 88 | 514 |
| University (calculus, linear algebra, probability & statistics, discrete maths) | 72 | 60 | 329 |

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

**Web app:** https://d2h3fdsl95u9lj.cloudfront.net (S3 + CloudFront). **API:** https://sfl0vm03ac.execute-api.eu-west-1.amazonaws.com (`GET /health` reports the deployed commit).

- `?demo=1` starts demo mode: fixed seed, English as the thinking language, German as the class language (same run every time).
- `/teacher` opens the teacher view.

## What is live vs. mocked

"In the browser" means no server and no AI call is involved.

| Part | What actually runs | Where in the code |
|---|---|---|
| **Diagnosis** | **Real.** Bayesian engine in the browser (TypeScript): next question by maximum expected information gain, stops at 90% confidence or 12 questions. No AI call during a diagnosis. | `frontend/src/engine/engine.ts` |
| Plan B engine | Off by default. `?engine=mock` switches to a scripted walk down the map (emergencies only). | `frontend/src/engine/mock.ts`, `index.ts` |
| **Start (intake)** | **Live AI when the API is deployed:** `POST /intake` → Bedrock, once, before the diagnosis. The ids it returns are checked against the graph in code, the learner confirms the placement (or picks a step on the map), and the text is never logged or stored. If intake is unavailable, the app offers the map instead. | `backend/app/intake.py`, `frontend/src/pages/Start.tsx` |
| **Answers, result map, blocking words, retry** | **Real**, in the browser, from static content. The result map marks each concept from the learner's own answers: green ✓ = answered right, red ✗ = answered wrong, grey = not asked. The next step (the diagnosed gap) is marked separately, and a language badge shows where a question was wrong in the class language but right in the learner's language. Colour is never the only signal. The retry repeats the start exercise and is graded against its answer; the learner's own text is shown as "What you wrote" and never graded. | `frontend/src/pages/` |
| **Content** | **Static files built offline** (`content/graph.json`, `content/bank/`). School and high-school map: the Math Coherence Map, no links added. University map: an AI draft, checked in code. Questions: AI-written, text-only templates whose answers are computed by code (sympy) and re-solved by a second AI pass, plus curated, sourced items. English is the source text; German, Turkish and Spanish are machine translations, checked in code, marked `machine` and labelled "auto-translated" (none human-reviewed yet). | `content/`, `backend/pipeline/v3/` |
| Gap step (maths root) | **Real:** the official standard statement for the gap concept (credited, "auto-translated" where machine-translated, English original one click away), then one new practice question from that concept, then the retry. No worked examples (`repairs` is empty in v2). | `frontend/src/pages/` |
| **On-demand translation** (any other language) | **Live AI when the API is deployed:** `POST /translate` → Bedrock (Claude Haiku) → automatic checks → DynamoDB cache, so each item and language is paid for once. Labelled "auto-translated". Any error → the app quietly keeps the class language. Called only after onboarding, never during a diagnosis. **Status:** deployed; `GET /health` reports the commit that is live. | `backend/app/`, `frontend/src/api/translate.ts` |
| App interface text | English, German, Turkish, Spanish. Other thinking languages see the interface in English (the exercises themselves are translated on demand when the API is live). | `frontend/src/i18n/` |
| **Teacher view** | **Simulated.** A made-up class, generated in the browser from a fixed seed with the real engine, labelled "Sample data". No real learner data exists anywhere. | `frontend/src/teacher/simulateClass.ts` |
| Demo mode | `?demo=1`: fixed seed and pre-filled languages, so the pitch runs the same way every time. Shows a "Demo mode" label. | `frontend/src/demo/` |
| Benchmark | **Simulated learners**: they test the search, not the teaching. Measured on the v2 content pack (see below). | `backend/benchmark/` |
| Concept map from a syllabus | **Not built.** Maps are built offline (expert graph plus checked AI drafts), never live. | |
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
Step by step: [`docs/DEPLOY.md`](docs/DEPLOY.md).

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
| [`docs/ABOUT.md`](docs/ABOUT.md) | Project write-up: inspiration, what it does, how it works, challenges, what's next |
| [`docs/PRODUCT.md`](docs/PRODUCT.md) | The product idea: problem, users, how it works, benchmark, competitors, risks |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | **Final decisions** (product, languages, engine, AI, tech), the **data contracts** for `content/`, and the claims we can defend |
| [`docs/BUILD_PLAN.md`](docs/BUILD_PLAN.md) | Technical spec: content files, engine API and parity trace, answer parser, HTTP API |
| [`docs/DEPLOY.md`](docs/DEPLOY.md) | How to deploy to AWS (and the kill switch) |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Pilot and scale roadmap |
| [`content/README.md`](content/README.md), [`content/SOURCES.md`](content/SOURCES.md) | How the content is built; credits for the expert graph and every question source, with licences |
| [`CLAUDE.md`](CLAUDE.md) | Conventions for AI-assisted development sessions on this repo |

## Repository structure

```
edurism/
├─ frontend/                 React + Vite + TypeScript + Tailwind
│  ├─ src/engine/            TypeScript diagnosis engine (runs in the browser, no AI calls)
│  ├─ src/pages/             start, exercise, diagnosis, reflection, result, repair, words, retry, credits, teacher
│  ├─ src/components/        concept map, language picker, answer input, flow shell, …
│  ├─ src/i18n/              interface text: en, de, tr, es
│  └─ public/content/        copied from /content at build time (gitignored)
├─ backend/                  Python + FastAPI
│  ├─ app/                   API: GET /health, POST /translate, POST /intake
│  ├─ engine/                reference engine (the TypeScript engine must match it)
│  ├─ benchmark/             simulated learners, LLM baseline, results
│  ├─ pipeline/              content pipeline; v3/ builds graph.json and bank/ (Bedrock + sympy + lint)
│  ├─ scripts/               extract_graph.py, bedrock_smoke.py
│  └─ tests/                 unit tests and the TypeScript ↔ Python parity tests
├─ content/                  graph.json + bank/ (what the app reads), content.json (v2 pack), schema, credits
│  └─ sources/               pipeline inputs: expert graph extract, curated questions, translations, audit log
├─ infra/                    deploy and smoke-test scripts, SAM template (AWS)
├─ branding/                 logo, palette and brand build scripts
├─ docs/                     product, decisions, spec, deploy, roadmap
├─ pitches/                  pitch material (slides, scripts, evidence)
├─ .github/workflows/        CI: backend ruff + pytest, frontend lint, typecheck, test, build
├─ dev.sh                    run frontend and backend locally
├─ CLAUDE.md
└─ README.md
```

## Contributing

One branch per change, small PRs into `main`, and `main` always runs (CI checks both halves). Change the `content/` format only together with [`docs/DECISIONS.md`](docs/DECISIONS.md), in the same PR.
