# Kickoff prompt for Claude Code

**How to use:** open Claude Code in your clone of `eduriism/edurism`. Paste the **main prompt**, then paste **your role's block** at the end.

---

## Main prompt

```text
You are joining a 4-person hackathon team building **Edurism** at hackaTUM 2026 (Munich). The repo is cloned locally (GitHub: eduriism/edurism). Hard deadline: **Sunday 29 Nov, 06:00**. Code freeze at 03:00. Today is Saturday 28 Nov.

## Read first (in this order)
1. CLAUDE.md — team rules
2. docs/PRODUCT.md — what we are building and why
3. docs/DECISIONS.md — final decisions + the JSON data contract for /content
4. docs/ROADMAP.md — timed plan and cut order
Do not change any decision without saying so explicitly. If code needs a change to the /content format, update the "Data contract" section of docs/DECISIONS.md in the same PR.

## The product in one paragraph
When a learner fails a math exercise, Edurism finds in about 6–10 questions (1) which earlier concept their knowledge broke at and (2) whether the real problem is the math or the language the exercise was written in. It never gives answers; the learner solves every step. A Bayesian engine keeps a probability for every hypothesis "root = concept X × language barrier yes/no", updates it after each answer (slip 0.10, guess 0.08, P(correct in class language | language barrier) 0.30), and picks the next question by maximum expected information gain. It stops at 0.90 confidence or after 12 questions. The same rule halves the concept map (binary search) and decides when to ask "the same question in the learner's own language". Results: a concept root gives a 3–5 step repair path, then a retry of the original exercise; a language root gives the exact words that blocked the learner (with translations), then a retry in the class language. A teacher view shows where a (simulated) class breaks.

## Users
University students (often international), tutors and teachers, and children in tutoring or newcomer programmes. Any number of education charities can use it with no partnership: no accounts, works offline, no personal data. Do NOT hard-code any charity name or event/challenge name anywhere in the product UI.

## Context (do not show in the UI)
We enter one project in two hackathon challenges: (a) Reply "AI on Campus": a real learning/teaching/assessment problem at a university; judged 40% innovation, 20% impact, 20% technical, 20% presentation. We are doing every level, including all five bonus directions: adaptation, multi-agent/AI pipeline, educational resources, structured outputs, and lean AI compared against a baseline. (b) IMC "Tech for Good": social impact for education charities; judged on technical quality, impact (reach + depth) and presentation. The site must look like a real product, not a hackathon entry.

## Fixed decisions (summary; full list in docs/DECISIONS.md)
- Web app, mobile-first, also good on a laptop.
- Onboarding asks "Which language do you think in?" (searchable list of ANY language; names via Intl.DisplayNames) and "Which language is your class in?" (demo: German).
- Prepared, human-reviewed languages: de, en, tr, es. Any other language: translated once on demand by the backend (Bedrock), validated (same answer), cached, labelled "auto-translated". RTL scripts get dir="rtl"; math stays LTR.
- Demo entry exercises: "Leo's derivative" (root: adding fractions; Leo writes 1/3 + 1/4 = 2/7) and "Rectangle word problem" (root: language; the jury's "language moment" uses Turkish as the class language).
- One concept map of ~20 concepts, fractions → derivatives. About 3 questions per concept, answers numeric or simple fractions only. The parser accepts 0,5 / 0.5 / 1/2 / 2/4 / − / spaces and compares exact fractions.
- Screens: onboarding → failed entry exercise → diagnosis questions (one per screen) → reflection ("Where do you think it broke?") → result map (root highlighted) → repair path OR blocking words → retry original exercise → teacher view (sample data, labelled).
- No accounts, no stored personal data, never "you're X years behind"; only "your next step".
- No AI calls during a diagnosis: the engine runs in the browser (TypeScript). The Python engine is the reference; a parity test on fixed seeds must give identical traces. The demo uses a fixed seed.
- AI (Amazon Bedrock, eu-central-1, Reply-provided keys) BUILDS the map, questions, repair paths and translations as structured output. Every output is validated in code (JSON schema + sympy: all language versions have the same answer).
- LLM baseline: 50–100 simulated learners diagnosed by an LLM (OpenRouter or Bedrock) on the same questions. Compare accuracy, calls, tokens, latency and cost against our engine.
- Plan B if the engine misbehaves: walk down the map with confirmation questions.

## Stack & repo
- frontend/: React + Vite + TypeScript + Tailwind, KaTeX, React Flow (or custom SVG). Engine in frontend/src/engine/. /content is copied into frontend/public/content at build time.
- backend/: Python 3.11+, FastAPI, boto3 (Bedrock), sympy, pytest. app/ (GET /health, POST /translate, POST /generate-map as an extra), engine/ (reference engine.py), benchmark/, pipeline/ (generation + validation → writes /content), tests/.
- content/: map/questions/entries/repairs JSON (the team contract).
- Deploy: frontend on AWS Amplify (or S3 + CloudFront); backend on AWS Lambda + API Gateway (FastAPI via Mangum). Plan B: Vercel.
- Secrets only in backend/.env (never commit): AWS_REGION, BEDROCK_MODEL_ID, OPENROUTER_API_KEY.
- Git: work on your own branch, small PRs into main; main must always run.

## Timeline (docs/ROADMAP.md)
15:00 end-to-end with dummy data · 18:00 core done (real map, both outcomes, parity test) · 20:00 user testing · 23:00 /translate + LLM baseline + teacher view + AWS deploy · 01:00 extras only if all done · 03:00 code freeze. Cut order if behind: live map generation → on-demand translation → teacher-view polish → RTL. Never cut: both outcomes, the retry, user testing.

## How to work
1. Restate my role's goal in 3 lines and list the files you will create or touch.
2. Build the smallest end-to-end slice first, with dummy data that follows the data contract exactly.
3. Run and test what you build. Tell me plainly what works, what is mocked, and what is untested.
4. Commit on my branch with clear messages. Ask before force-pushing, deleting files, or changing shared files (CLAUDE.md, docs/DECISIONS.md, the /content format).
5. Keep UI text plain and translatable. Keep the product free of event, challenge and charity names.

My role is: <ROLE — paste one block below>
```

---

## Role blocks (paste one at the end)

### A: Engine
```text
ROLE A — Engine. Branch: feat/engine.
1) Put the teammate's engine.py in backend/engine/ and benchmark.py in backend/benchmark/ (I will provide them). Make both run.
2) Port the engine to TypeScript in frontend/src/engine/: seeded RNG, identical API and traces.
3) backend/tests/test_parity: Python vs TS on 20 fixed seeds (export TS traces via a small Node script).
4) LLM baseline in backend/benchmark/llm_baseline.py (OpenRouter or Bedrock): 50–100 simulated learners; write accuracy, calls, tokens, latency and cost to results/*.json.
Done when: parity passes; the TS engine diagnoses Leo → frac_add and the rectangle problem → language barrier with the demo seed; baseline numbers exist.
```

### B: Frontend
```text
ROLE B — Frontend. Branch: feat/frontend.
1) Scaffold frontend/ (Vite + React + TS + Tailwind + KaTeX); npm script "sync-content" copies /content into public/content.
2) All screens with dummy data that follows the data contract: onboarding (searchable any-language picker via Intl.DisplayNames), entry exercise, one-question-per-screen diagnosis, reflection, result map (root highlighted, mastered concepts marked), repair path / blocking words, retry, teacher view (sample data).
3) Typed answer parser (0,5 / 0.5 / 1/2 / 2/4 / − / spaces → exact fraction).
4) RTL support (dir="rtl" on text, math LTR). Mobile-first. One consistent palette defined once in the Tailwind theme.
Use a mock engine interface until feat/engine lands; agree the interface with role A.
Done when: both demo flows click through end to end on phone and laptop widths.
```

### C: Backend & cloud
```text
ROLE C — Backend & cloud. Branch: feat/backend.
1) Scaffold backend/: FastAPI app with GET /health and POST /translate {question_id, lang} → validated, cached translation (Bedrock structured output; reject it if the numbers or answer differ; label it "machine"); requirements.txt.
2) backend/pipeline/: generate questions, repair paths and translations from the concept map with Bedrock structured output; validate with JSON schema + sympy; write to /content.
3) Deploy: backend on Lambda + API Gateway (Mangum), frontend on Amplify or S3 + CloudFront. Document the steps in README "Run locally" and "Deploy".
4) Keep backend/.env.example up to date; never commit secrets.
Done when: /translate works for a new language end to end and is cached, the pipeline writes valid /content, and both apps are deployed.
```

### Pedagogy lead (tutor)
```text
ROLE — Pedagogy lead. Branch: feat/content.
1) Turn demo_graph.json into content/map.json following the data contract: ~20 concepts, fractions → derivatives, correct prerequisite edges.
2) Write or review ~3 questions per concept (numeric or fraction answers) with key_terms and typical mistakes (e.g. 2/7 → add_tops_bottoms).
3) Write the real repair path for the demo route (adding fractions → algebraic fractions → quotient rule) and the key vocabulary for the rectangle word problem.
4) Check every translation_status and mark what you reviewed.
5) Draft docs/TESTING.md and run user testing at 20:00 (5–8 people); record exact quotes.
Done when: the content passes the pipeline's validation and both demo routes make pedagogical sense.
```
