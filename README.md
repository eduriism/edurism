# Edurism

**Find where learning broke, and whether it's the math or the language.**

When a learner fails an exercise, Edurism finds in about 6–10 questions **which earlier concept their knowledge broke at**, and **whether the real problem is the math or the language** the exercise was written in. It never gives answers: the learner solves every step. Edurism only decides which question to ask next, then shows where to start repairing.

> Status: **work in progress for hackaTUM 2026.** Submission deadline: **Sun 29 Nov, 06:00.** This file holds the **final decisions** and the **build plan**. If you change a decision, tell the team and add a line to the changelog at the bottom.

---

## 1. Who it's for

| User | Situation | What Edurism gives them |
|---|---|---|
| **University student** (first semester, often international) | Failed an exercise and doesn't know why | The concept where it broke, whether it's the language, a short repair path, and a retry |
| **Tutor or teacher** (university tutorials, schools, tutoring charities) | Many learners, no time for 1:1 diagnosis | An overview of where their group breaks, and who needs language support rather than more math |
| **Child in math tutoring** (first intended charity user: The Bridge Learning Interventions, Amsterdam) | Fails math taught in a language they're still learning | A fair diagnosis that doesn't confuse language with math ability. Only "your next step", never "you're behind" |

---

## 2. Final decisions

### Product
| # | Decision |
|---|---|
| P1 | **Web app**, mobile-first, that also looks good on a laptop. |
| P2 | **Onboarding asks:** "Which language do you think in?" (searchable list of **any language in the world**) and "Which language is your class in?" |
| P3 | **Two demo entry exercises:** **Leo's derivative** (the problem is a math concept: adding fractions) and **the rectangle word problem** (the problem is the language). |
| P4 | **One concept map** of about 20 concepts, from fractions to derivatives. Kids enter at the bottom, Leo at the top. |
| P5 | **Answers** are typed numbers or simple fractions only. The parser accepts `0,5`, `0.5`, `1/2`, `2/4`, the `−` sign and spaces. No grading of algebraic expressions. |
| P6 | **Screens:** onboarding → failed entry exercise → diagnosis questions → reflection ("Where do you think it broke?") → result map → repair path *or* blocking words → **retry the original exercise** → teacher view. |
| P7 | **Two outcomes:** *concept root* → 3–5 step repair path with a worked example and 2 exercises per step; *language root* → the exact words that blocked them, with translation, then a retry in the class language. |
| P8 | **Teacher view:** minimal, built from a **simulated class**, labelled as sample data. |
| P9 | **No accounts, no stored personal data**, no "you're X years behind" labels. |
| P10 | **Colours:** any consistent palette for now; finalised later in one place (Tailwind theme). |

### Languages
| # | Decision |
|---|---|
| L1 | Learners can pick **any language**. Names come from the browser's built-in `Intl.DisplayNames`, so no language list ships with the app. |
| L2 | **Prepared and human-reviewed:** German, English, Turkish, Spanish, plus Dutch for the kids' path, plus any language a teammate can review. |
| L3 | **Any other language** is translated **once, on demand** by the backend (Bedrock), checked automatically (same numbers, same answer), **cached**, and labelled *"auto-translated"*. |
| L4 | **Class language:** German for the university story, Dutch for the kids' story (The Bridge is in Amsterdam). |
| L5 | **Right-to-left** scripts (Arabic, Persian, Urdu, Hebrew) use `dir="rtl"` on text; math stays left-to-right; Noto fonts. |

### Engine (diagnosis)
| # | Decision |
|---|---|
| E1 | **Hypotheses:** one root concept × language barrier yes/no. |
| E2 | **Bayesian update** after every answer, with slip 10% and guess 8%. P(correct in class language with a language barrier) is 30%. |
| E3 | **Next question** = maximum expected information gain. This one rule produces both the halving of the map *and* the "same question in your language" check. Question order is never hard-coded. |
| E4 | **Stop** at 90% confidence or after 12 questions. |
| E5 | **Runs in the browser (TypeScript)**, so there are no AI calls during a diagnosis. The **Python engine is the reference**, with a parity test on fixed seeds. |
| E6 | **Demo uses a fixed seed**, so the jury demo is predictable. |
| E7 | **Plan B** if the engine misbehaves: walk down the map with confirmation questions. |

### AI (all Reply bonus levels)
| # | Decision |
|---|---|
| A1 | **Amazon Bedrock** (Reply keys, `eu-central-1`) **builds** the map, questions, repair paths and translations as **structured output**. |
| A2 | **Every AI output is validated in code** (JSON schema and sympy: every language version must have the same answer). |
| A3 | **On-demand translation** for unprepared languages (L3) is the only AI call a learner can trigger, and it's cached. |
| A4 | **LLM baseline** for the lean-AI comparison: 50–100 simulated learners diagnosed by an LLM (OpenRouter/Bedrock) with the same questions, comparing accuracy, calls, tokens, latency and cost. |
| A5 | **Adaptation:** every question depends on the previous answers (E3). Optional: tutor-set prior weights for common break points. |
| A6 | **Extra, only if the core is done by Sat 18:00:** generate a concept map live from any syllabus text. |

### Charity (IMC)
| # | Decision |
|---|---|
| C1 | **First intended user:** **The Bridge Learning Interventions** (Amsterdam, high-dosage math tutoring, on IMC's "charities we sponsor" slide). |
| C2 | Positioning: *usable by anyone who teaches; The Bridge is the first intended user, with no partnership yet.* Revisit after talking to IMC. |

### Tech and repo
| # | Decision |
|---|---|
| T1 | **One repo, `eduriism/edurism`**, with **separate `frontend/` and `backend/` folders** plus a shared `content/`. |
| T2 | **Frontend:** React + Vite + TypeScript + Tailwind, KaTeX for math, React Flow (or custom SVG) for the map. The TS engine lives in `frontend/src/engine/`. |
| T3 | **Backend:** Python + FastAPI. It holds the reference engine, the benchmark, the content pipeline, the translate API and the LLM baseline. |
| T4 | **Deployment:** frontend on **AWS Amplify** (or S3 + CloudFront); backend on **AWS Lambda + API Gateway** (FastAPI via Mangum). Plan B: Vercel for the frontend. |
| T5 | **Secrets:** never committed. Use `.env` locally and Lambda environment variables or Secrets Manager in the cloud. |
| T6 | **Git:** one branch per person, PRs into `main`, and **`main` always runs**. The `content/` format changes only with team agreement. |

---

## 3. Repository structure

```
edurism/
├─ frontend/                 React + Vite + TS + Tailwind
│  ├─ src/engine/            TypeScript diagnosis engine (browser, no AI calls)
│  ├─ src/screens/           onboarding, exercise, question, reflection, result, repair, teacher
│  ├─ src/components/        map view, language picker, math input, …
│  └─ public/content/        copied from /content at build time (npm run sync-content)
├─ backend/                  Python + FastAPI
│  ├─ app/                   API: POST /translate, POST /generate-map (extra), GET /health
│  ├─ engine/                reference engine (engine.py)
│  ├─ benchmark/             benchmark.py, simulated learners, LLM baseline, results/*.json
│  ├─ pipeline/              Bedrock generation + sympy validation → writes /content
│  └─ tests/                 parity test (Python vs TS traces), validation tests
├─ content/                  THE SHARED CONTRACT: map.json, questions.json, repairs.json, entries.json
├─ docs/                     pitch notes, user-testing notes, screenshots
├─ CLAUDE.md                 conventions for every Claude Code session
└─ README.md                 this file
```

---

## 4. The data contract (`content/`)

Start from `demo_graph.json`. If its field names differ, change **this section** once, today, and everyone follows it.

```json
{
  "version": "1.0",
  "concepts": [
    { "id": "frac_add", "layer": 2, "prereqs": ["frac_equiv"],
      "name": { "en": "Adding fractions", "de": "Brüche addieren", "nl": "Breuken optellen" } }
  ],
  "questions": [
    { "id": "frac_add_1", "concept": "frac_add",
      "answer": "7/12", "answer_type": "fraction",
      "text": { "de": "…", "en": "…", "tr": "…", "es": "…", "nl": "…" },
      "key_terms": [ { "id": "denominator", "text": { "de": "Nenner", "en": "denominator", "nl": "noemer", "tr": "payda" } } ],
      "mistakes": [ { "answer": "2/7", "misconception": "add_tops_bottoms" } ],
      "translation_status": { "de": "human", "en": "human", "tr": "reviewed", "es": "reviewed", "nl": "reviewed" }
    }
  ],
  "entries": [
    { "id": "entry_derivative", "persona": "leo", "concept": "deriv_quotient", "class_language": "de", "text": { "de": "…", "en": "…" } },
    { "id": "entry_rectangle", "persona": "child", "concept": "area_rect_word", "class_language": "nl", "text": { "nl": "…", "en": "…", "tr": "…" } }
  ],
  "repairs": [
    { "concept": "frac_add", "steps": [ { "title": { "en": "…" }, "worked_example": { "en": "…" }, "exercises": ["frac_add_r1", "frac_add_r2"] } ] }
  ]
}
```
- `answer_type`: `integer` | `decimal` | `fraction`
- `translation_status`: `human` | `reviewed` | `machine` (machine = generated on demand and labelled "auto-translated")

---

## 5. Roles

| Role | Owns |
|---|---|
| **Pedagogy lead (tutor)** | Concept map, content review, repair paths, pitch |
| **A: Engine** | TS engine, Python parity test, benchmark, LLM baseline |
| **B: Frontend** | Screens, map visual, language picker, RTL, teacher view |
| **C: Backend and cloud** | FastAPI, content pipeline (Bedrock + sympy), `/translate`, deployment on AWS |

Write names here: Pedagogy ____ · A ____ · B ____ · C ____

---

## 6. Plan to Sun 06:00

| When | Milestone | Done when |
|---|---|---|
| **Now → 12:30** | Repo pushed; `content/` format agreed; AWS + OpenRouter keys set up locally; everyone runs the app | `frontend` starts; `backend` `/health` answers |
| **Sat 15:00** | **End-to-end with dummy data** | Onboarding → entry → questions → reflection → result → repair → retry clicks through |
| **Sat 18:00** | **Core done** | Real map (~20 concepts), ~60 questions in DE/EN/TR/ES (+ NL for the kids' path), TS engine matches Python on the parity test, both outcomes work |
| **Sat 20:00** | **User testing** | 5–8 people tested (international students + a tutor), quotes in `docs/TESTING.md` |
| **Sat 23:00** | **Level 3 and cloud** | `/translate` live with caching, LLM baseline numbers in, teacher view, deployed on AWS |
| **Sun 01:00** | **Extras** (only if everything above is done) | Live map generation from syllabus text, RTL polish |
| **Sun 03:00** | **Code freeze** | `main` deployed and tagged |
| **Sun 03:30** | **Backup video** | Both outcomes recorded |
| **Sun 04:00–05:15** | **Pitch rehearsal** | Both 3-minute pitches, 3 runs each with a timer |
| **Sun 05:30** | **Submit** | Before 06:00, with a buffer |

**Cut in this order if behind:** live map generation → on-demand translation (keep prepared languages) → teacher view polish → RTL.
**Never cut:** both outcomes, the retry, user testing, rehearsal.

---

## 7. Running locally (fill in as the code lands)

```bash
# frontend
cd frontend && npm install && npm run dev

# backend
cd backend && python -m venv .venv && .venv/Scripts/activate   # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt && uvicorn app.main:app --reload
```
Environment variables (`backend/.env`, never committed): `AWS_REGION=eu-central-1`, `BEDROCK_MODEL_ID=…`, `OPENROUTER_API_KEY=…`.

---

## 8. Claims we can defend (for the pitch, later)

- **Dropout:** about **50%** of university bachelor students in math and natural sciences (DZHW 2022, 2020 cohort).
- **AI over-reliance:** Bastani et al., PNAS 2025. About 1,000 high-school students scored **17% lower** once unguarded GPT-4 was removed.
- **TUM's own AI-tutor trial** (Bassner et al. 2026): exercise scores went up, with no measurable difference in learning.
- **Benchmark:** *"simulated learners test the search, not the teaching."*
- **Verify before using:** Eedi CC BY 4.0 licence, The Bridge "3+ years behind", the EDM 2026 paper.

---

## Changelog
- 2026-11-28: v1.0 final decisions and plan.
