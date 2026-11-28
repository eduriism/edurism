# Edurism: final decisions

These are **final** unless the whole team agrees to change a line. Record every change in the changelog at the bottom.

## Product
| # | Decision |
|---|---|
| P1 | **Web app**, mobile-first, that also looks good on a laptop. |
| P2 | **Onboarding asks:** "Which language do you think in?" (searchable list of **any language in the world**) and "Which language is your class in?" |
| P3 | **Two demo entry exercises:** **Leo's derivative** (root: a math concept, adding fractions) and **the rectangle word problem** (root: language). |
| P4 | **One concept map**, about 20 concepts from fractions to derivatives. Children enter at the bottom, Leo at the top. |
| P5 | **Answers:** typed numbers or simple fractions only. The parser accepts `0,5`, `0.5`, `1/2`, `2/4`, `−` and spaces. No algebraic expressions are graded. |
| P6 | **Screens:** onboarding → failed entry exercise → diagnosis questions → reflection ("Where do you think it broke?") → result map → repair path *or* blocking words → **retry the original exercise** → teacher view. |
| P7 | **Two outcomes.** *Concept root*: 3–5 step repair path, each step with a worked example and 2 exercises. *Language root*: the blocking words with translations, then a retry in the class language. |
| P8 | **Teacher view:** minimal, built on a **simulated class** and labelled as sample data. |
| P9 | **No accounts, no stored personal data**, and no "you're X years behind" labels. |
| P10 | **Colours:** any consistent palette for now. Finalise later in one place (Tailwind theme). |

## Charities
| # | Decision |
|---|---|
| C1 | **Not tied to one charity.** Built so that **any number of education charities** can use it with no partnership or integration: no accounts, works offline, near-zero cost per learner, no personal data. |
| C2 | In the IMC pitch, describe the kinds of organisations that can use it (free tutoring programmes, weekend schools, newcomer programmes). Don't claim any partnership. |

## Languages
| # | Decision |
|---|---|
| L1 | Learners can choose **any language**. Language names come from the browser's built-in `Intl.DisplayNames`, so no list ships with the app. |
| L2 | **Prepared and human-reviewed:** German, English, Turkish, Spanish, plus any language a teammate can review. |
| L3 | **Any other language** is translated **once on demand** by the backend (Bedrock), checked automatically (same numbers, same answer), **cached**, and labelled *"auto-translated"*. |
| L4 | **The class language is selectable.** The demo uses German, which fits Munich. Turkish is used only for the jury's language moment. |
| L5 | **Right-to-left** scripts (Arabic, Persian, Urdu, Hebrew) get `dir="rtl"` on text; math stays left-to-right. Use Noto fonts. |

## Engine (diagnosis)
| # | Decision |
|---|---|
| E1 | **Hypotheses:** one root concept × language barrier (yes/no). |
| E2 | **Bayesian update** after every answer. Slip 10%, guess 8%. P(correct in class language with a language barrier) = 30%. |
| E3 | **Next question** = maximum expected information gain. This one rule produces both the halving of the map and the "same question in your language" check. Question order is never hard-coded. |
| E4 | **Stop** at 90% confidence or after 12 questions. |
| E5 | **Runs in the browser (TypeScript)**, so there are no AI calls during a diagnosis. The **Python engine is the reference**, with a parity test on fixed seeds. |
| E6 | **The demo uses a fixed seed** so it's predictable. |
| E7 | **Plan B** if the engine misbehaves: walk down the map with confirmation questions. |

## AI (we're doing all Reply levels)
| # | Decision |
|---|---|
| A1 | **Amazon Bedrock** (Reply keys, `eu-west-1`) **builds** the map, questions, repair paths and translations as **structured output**. |
| A2 | **Every AI output is validated in code:** JSON schema, plus sympy to check that every language version has the same answer. |
| A3 | **On-demand translation** (L3) is the only AI call a learner can trigger, and the result is cached. |
| A4 | **LLM baseline** for the lean-AI comparison: 50–100 simulated learners diagnosed by an LLM (OpenRouter/Bedrock) on the same questions. Compare accuracy, calls, tokens, latency and cost. |
| A5 | **Adaptation:** every question depends on the previous answers (E3). Optional: tutors can set prior weights for common break points. |
| A6 | **Extra, only if the core is done by Sat 18:00:** generate a concept map live from any syllabus text. |

## Tech and repo
| # | Decision |
|---|---|
| T1 | **One repo, `eduriism/edurism`**, with **separate `frontend/` and `backend/` folders** plus a shared `content/`. |
| T2 | **Frontend:** React + Vite + TypeScript + Tailwind, KaTeX for math, React Flow (or custom SVG) for the map. The TS engine lives in `frontend/src/engine/`. |
| T3 | **Backend:** Python + FastAPI. It holds the reference engine, benchmark, content pipeline, translate API and LLM baseline. |
| T4 | **Deployment:** frontend on **AWS Amplify** (or S3 + CloudFront), backend on **AWS Lambda + API Gateway** (FastAPI via Mangum). Plan B: Vercel for the frontend. |
| T5 | **Secrets are never committed.** Use `.env` locally and Lambda environment variables or Secrets Manager in the cloud. |
| T6 | **Git:** one branch per person, PRs into `main`, and **`main` always runs**. Change the `content/` format only with team agreement. |

## Data contract (`content/`)
Start from `demo_graph.json`. If its field names differ, change **this section** once, today, and everyone follows it.

```json
{
  "version": "1.0",
  "concepts": [
    { "id": "frac_add", "layer": 2, "prereqs": ["frac_equiv"],
      "name": { "en": "Adding fractions", "de": "Brüche addieren" } }
  ],
  "questions": [
    { "id": "frac_add_1", "concept": "frac_add",
      "answer": "7/12", "answer_type": "fraction",
      "text": { "de": "…", "en": "…", "tr": "…", "es": "…" },
      "key_terms": [ { "id": "denominator", "text": { "de": "Nenner", "en": "denominator", "tr": "payda" } } ],
      "mistakes": [ { "answer": "2/7", "misconception": "add_tops_bottoms" } ],
      "translation_status": { "de": "human", "en": "human", "tr": "reviewed", "es": "reviewed" }
    }
  ],
  "entries": [
    { "id": "entry_derivative", "persona": "leo", "concept": "deriv_quotient", "class_language": "de", "text": { "de": "…", "en": "…" } },
    { "id": "entry_rectangle", "persona": "child", "concept": "area_rect_word", "class_language": "de", "text": { "de": "…", "en": "…", "tr": "…" },
      "answer": "40", "answer_type": "integer", "attempt": "26",
      "key_terms": [ { "id": "area", "text": { "de": "Flächeninhalt", "en": "area", "tr": "alan" } } ],
      "translation_status": { "de": "machine", "en": "machine", "tr": "machine" } }
  ],
  "repairs": [
    { "concept": "frac_add", "steps": [ { "title": { "en": "…" }, "worked_example": { "en": "…" }, "exercises": ["frac_add_r1", "frac_add_r2"] } ] }
  ]
}
```
- `answer_type`: `integer` | `decimal` | `fraction`
- `translation_status`: `human` | `reviewed` | `machine` (machine = generated on demand and labelled "auto-translated")
- **One file:** all content lives in `content/content.json`, holding exactly the object above.
- **Schema:** `content/schema.json` is its JSON Schema (draft 2020-12). `backend/pipeline/validate.py` checks the schema plus ids, prerequisite cycles, answers and numbers across languages.
- **Math in text:** any text field may contain inline LaTeX between `$…$` (e.g. `"Berechne $\\frac{1}{3} + \\frac{1}{4}$."`). The frontend renders it with KaTeX, always LTR.
- **Entries, optional fields:** `answer` + `answer_type` (the original exercise's correct answer, for the retry; always together), `attempt` (the learner's failed answer, shown on the entry screen), `key_terms` and `translation_status` (same shape as on questions; entry key terms count as blocking words).

## Claims we can defend in the pitch
- **Dropout:** about half of university bachelor students in mathematics and natural sciences (DZHW 2022, 2020 cohort).
- **AI over-reliance:** Bastani et al., PNAS 2025. About 1,000 high-school students scored **17% lower** once unguarded GPT-4 was removed.
- **TUM's own AI-tutor trial** (Bassner et al. 2026): exercise scores went up, with no measurable difference in learning.
- **Benchmark:** say *"simulated learners test the search, not the teaching."*
- **Verify before using:** the Eedi CC BY 4.0 licence, the EDM 2026 paper, and the Duisburg-Essen project.

## Changelog
- 2026-11-28: v1.0 final decisions. Not tied to any single charity.
- 2026-11-28: Data contract detail: one file `content/content.json` with `content/schema.json`; inline math as `$…$` LaTeX; optional `answer`, `answer_type`, `attempt`, `key_terms`, `translation_status` on entries (agreed by Aditya). Existing fields unchanged.
- 2026-11-28: Region `eu-west-1` (A1) and a script-based deploy (`infra/deploy.py`, boto3), because the event AWS account allows only `eu-west-1` and denies CloudFormation/SAM and Amplify. Frontend hosting is S3 + CloudFront (BUILD_PLAN 4.6 Plan B, already allowed by T4). Details in `docs/DEPLOY.md`.
