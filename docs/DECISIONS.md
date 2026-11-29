# Edurism: final decisions

These are **final** unless the whole team agrees to change a line. Record every change in the changelog at the bottom.

## Product
| # | Decision |
|---|---|
| P1 | **Web app**, mobile-first, that also looks good on a laptop. |
| P2 | **Onboarding asks:** "Which language do you think in?" (searchable list of **any language in the world**) and "Which language is your class in?" |
| P3 | **Open-ended start (v3).** The learner pastes the problem they got wrong (optionally with their answer), or says what they struggle with, in any language. `POST /intake` places it on the concept graph (A3) and the learner **confirms** the concept (or picks an alternative, or picks a step on the map themselves); it never starts by itself. If the problem belongs to a concept without exercises, or isn't maths, the app says so plainly. The start exercise is a bank question of that concept (the learner's own problem is shown as "What you wrote" and never graded). Example problems are only suggestions. *(v2's three fixed topics and local topic search are gone; a static v2 pack still runs for tests.)* |
| P4 | **One merged concept graph (v3).** School and high school: the whole **Math Coherence Map** (396 Common Core standards, 757 `buildsTowards` links, Learning Commons Knowledge Graph v1.17.0), no links added. University: an Edurism concept map drafted with AI per area and checked in code (`review: ai_draft` until a tutor reviews it), with "bridge" links into high-school standards. Every concept stays in the graph; it is **offered** only with at least `min_questions` (2) bank questions. A diagnosis runs on a session pack of at most 12 concepts around the start (`engine/session.py`). |
| P5 | **Answers:** typed numbers or simple fractions only. The parser accepts `0,5`, `0.5`, `1/2`, `2/4`, `−` and spaces. No algebraic expressions are graded. |
| P6 | **Screens:** landing → `/start` (two language questions, then "What did you get wrong, or what are you struggling with?" + optional answer + level, example chips, placement card, and a map picker) → entry exercise (bank question + "What you wrote") → diagnosis → reflection → result map → repair *or* blocking words → retry → teacher view. Licences live on `/credits` only (one footer link; each question has a collapsed "Source" note). |
| P7 | **Two outcomes.** *Concept root:* the official standard statement for that concept (in the learner's language where a translation exists, credited "Official standard (Common Core)", labelled "auto-translated" when machine-translated, with the English original one click away), then **one new practice question from that concept** (no worked examples in v2; if no unused question exists, straight to the retry), then the **retry of the original problem, graded against its answer**. *Language root:* the blocking words with translations, then a retry in the class language. *(v1's 3–5 step repair paths with worked examples were AI-written and were removed; `repairs` is `[]` in v2. Worked examples from curated, licensed sources are planned.)* |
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
| L2 | **Prepared (shipped):** English (source), German, Turkish, Spanish (machine, not yet reviewed). Any language a teammate reviews moves to `reviewed`. |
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
| A1 | **Amazon Bedrock** (`eu-west-1`) with structured output (forced tool) for: **translation**, **question writing** (offline, `pipeline/v3/generate_bank.py`), **university map drafting** (offline), **short concept labels** (offline) and **intake** (A3). AI never decides an answer: code computes every answer with sympy from the model's template, and a second AI pass must solve each question to the same value. |
| A2 | **Every AI output is validated in code:** JSON schema, plus sympy to check that every language version has the same answer. |
| A3 | **Learner-triggered AI calls:** `POST /intake` (two calls, once, before the diagnosis; ids checked against the graph in code; the text is never logged or stored) and `POST /translate` for unprepared languages (cached). **No AI during the diagnosis.** |
| A4 | **LLM baseline** for the lean-AI comparison: 50–100 simulated learners diagnosed by an LLM (OpenRouter/Bedrock) on the same questions. Compare accuracy, calls, tokens, latency and cost. |
| A5 | **Adaptation:** every question depends on the previous answers (E3). Optional: tutors can set prior weights for common break points. |
| A6 | ~~Generate a concept map live from any syllabus text.~~ *Superseded in v3: maps are built offline (expert graph + reviewed AI drafts), never live.* |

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
This section is the contract for `content/content.json`. Change it only with team agreement, in the same PR as the code, and record the change in the changelog. Current version: **"2.0"** (2026-11-28).

```json
{
  "version": "2.0",
  "concepts": [
    { "id": "ccss_3_md_c_7_b", "layer": 2, "prereqs": ["ccss_3_md_c_7_a"],
      "name": { "en": "…", "de": "…" },
      "statement": { "en": "Multiply side lengths to find areas of rectangles with whole-number side lengths in the context of solving real world and mathematical problems, and represent whole-number products as rectangular areas in mathematical reasoning.", "de": "…" },
      "translation_status": { "en": "human", "de": "machine" },
      "source": { "name": "Common Core State Standards for Mathematics, 3.MD.C.7.b (Learning Commons Knowledge Graph v1.17.0, Math Coherence Map)",
                  "url": "https://cdn.learningcommons.org/knowledge-graph/v1.17.0/exports/nodes.jsonl",
                  "license": "CC BY 4.0", "code": "3.MD.C.7.b",
                  "statement": "Multiply side lengths to find areas of rectangles with whole-number side lengths in the context of solving real world and mathematical problems, and represent whole-number products as rectangular areas in mathematical reasoning.",
                  "adapted": false, "note": "label shortened from the standard text" } }
  ],
  "questions": [
    { "id": "ccss_3_md_c_7_b_1", "concept": "ccss_3_md_c_7_b",
      "answer": "…", "answer_type": "integer",
      "text": { "en": "…", "de": "…", "tr": "…", "es": "…" },
      "key_terms": [ { "id": "area", "text": { "en": "area", "de": "Flächeninhalt", "tr": "alan" } } ],
      "translation_status": { "en": "human", "de": "machine", "tr": "machine", "es": "machine" },
      "source": { "name": "…", "url": "https://…", "license": "CC BY 4.0", "adapted": false }
    }
  ],
  "entries": [
    { "id": "entry_area_rect", "persona": "learner", "concept": "ccss_3_md_c_7_b", "class_language": "de",
      "text": { "en": "…", "de": "…" }, "answer": "…", "answer_type": "integer",
      "key_terms": [ { "id": "area", "text": { "en": "area", "de": "Flächeninhalt" } } ],
      "translation_status": { "en": "human", "de": "machine" },
      "source": { "name": "…", "url": "https://…", "license": "CC BY 4.0", "adapted": false } }
  ],
  "repairs": [],
  "topics": [
    { "entry_id": "entry_area_rect",
      "title": { "en": "Area of rectangles", "de": "…" },
      "aliases": { "en": ["area", "rectangle", "length times width"], "de": ["…"] },
      "translation_status": { "en": "human", "de": "machine" } }
  ]
}
```
The `…` values are placeholders, not content. The real items, with their sources, are in `content/content.json` and listed in `content/sources/QUESTIONS.md`.

- `answer_type`: `integer` | `decimal` | `fraction`
- `translation_status`: `human` | `reviewed` | `machine`. `machine` = AI translation (shipped pipeline or on-demand `/translate`), always labelled "auto-translated" in the UI; `en` is the source text (`human`). `reviewed` = a machine translation a person has checked.
- **One file:** all content lives in `content/content.json`, holding exactly the object above.
- **Schema:** `content/schema.json` is its JSON Schema (draft 2020-12). `backend/pipeline/validate.py` checks the schema plus ids, prerequisite cycles, answers and numbers across languages.
- **Math in text:** any text field may contain inline LaTeX between `$…$` (e.g. `"Berechne $\\frac{1}{3} + \\frac{1}{4}$."`). The frontend renders it with KaTeX, always LTR.
- **Concepts, optional fields (v2.0):** `statement` (localized text: the official standard statement per language; `statement.en` must equal `source.statement` verbatim; `de`/`tr`/`es` are machine translations) and `translation_status` (one status per language, covering both `name` and `statement`; `en` = `human` only means "not machine-translated": the short English label is ours, the English statement is the official text). `source.statement` stays a plain English string, the citation record. The validator checks `statement.en == source.statement` and that every language present has a status.
- **`topics`** (optional root field, added in v2.0): one per entry a learner can choose. `entry_id` must be an existing entry; `title` and `aliases` are localized (`aliases` = a list of search words per language). Titles and aliases in other languages are machine translations. `topics[].translation_status` (one status per language) covers both `title` and `aliases`. The app uses them for topic search and for the list of covered topics.
- **Entries, optional fields:** `answer` + `answer_type` (the original exercise's correct answer, for the retry; always together; **required in v2.0**), `attempt` (the learner's failed answer, shown on the entry screen), `key_terms` and `translation_status` (same shape as on questions; entry key terms count as blocking words).

### `source` (added in v2.0)
An optional `source` object on concepts, questions and entries. Its shape:

```json
"source": {
  "name": "Illustrative Mathematics, Grade 7, Unit 8, Lesson 5, Practice Problem 2",
  "url": "https://…",
  "license": "CC BY 4.0",
  "attribution": "© Illustrative Mathematics, CC BY 4.0",
  "code": "7.SP.C.7",
  "statement": "Develop a probability model …",
  "adapted": false,
  "note": "…"
}
```
- **Required:** `name` (the exact item or standard), `url` (the page opened and checked during curation; the URL is recorded), `license` (exact, e.g. `CC BY 4.0`).
- **Optional:** `attribution`; `code` (the standard code; **required on concepts**); `statement` (the official standard text, on concepts); `adapted` (`true` if anything was changed; set it whenever wording or answer differ from the source); `note` (what was changed, or how the answer was obtained).
- `content/schema.json` holds the exact shape; `backend/pipeline/validate.py` also checks the licence.
- **Allowed licence strings (v2):** `CC0`, `CC0 1.0`, `CC BY 3.0`, `CC BY 4.0`, `CC BY-SA 4.0` (items marked; share-alike applies to them), `MIT`, `Public Domain`, `US Public Domain`. Nothing NC or ND. `url` must be `https`. Not accepted, among others: OpenStax, IM v.360, IM Tasks (tasks.illustrativemathematics.org), EngageNY / Eureka Math. Full list: `content/SOURCES.md`.

### Rules for v2.0 content
- `version` is `"2.0"`.
- **`source` is required** on every concept, question and entry. The validator (`backend/pipeline/validate.py`) rejects v2 content without it. (In the format it stays optional, so v1 files still parse.)
- **No AI-written maths.** Questions, entries and answers come from the cited source. Their wording stays verbatim; any change (for example a multi-part problem reduced to one part, or units removed from the answer) sets `adapted: true` and is described in `note`.
- **Concept labels are ours, statements are verbatim.** `name.en` is a short label shortened from the official standard text (our wording, never claimed as verbatim; `note: "label shortened from the standard text"`). The full official statement is kept verbatim in `source.statement` and shown with its source, so the concept's `source.adapted` is `false`.
- **Answers:** the source's answer key when it has one. Otherwise the answer is computed and verified in code (sympy / exact fractions), with `adapted: true` and `note: "answer computed and verified by code"`.
- **Concepts** come from the Math Coherence Map. `id` = `ccss_` + the standard code in lower case, with every run of non-alphanumeric characters replaced by `_` (`8.EE.C.7.b` → `ccss_8_ee_c_7_b`). `prereqs` use only `buildsTowards` edges from the data; never add an edge that isn't there. `layer` = the longest path from a root in the selected subgraph.
- **At least 2 questions per concept (pruning rule, no invented edges, ever).** A concept with fewer than 2 sourced questions is dropped **together with every ancestor that no longer reaches the topic target through kept concepts**. Edges are never rewired or added.
- **No orphan concepts:** every concept lies on the route to some entry's target.
- **Entries require `answer` + `answer_type`** in v2 (the retry is graded against them), plus `key_terms` where the text has subject words, and `source`.
- **Question id** = `<concept id>_<n>` (n = 1, 2, …). n need not be contiguous: pruned items keep their ids, since cached translations and the frontend key on them (`ccss_7_ee_a_1` has `_2` and `_3` only).
- **`text` / `name` / `title`:** `en` is the source language, with `translation_status.en = "human"` (written by the source's authors). Everything a learner reads is translated by the pipeline: questions, entries (text and key terms), concept names and statements, topic titles (AI, status `machine`, labelled "auto-translated").
- **`key_terms`** (0–3 per item): subject words that literally occur in the source text; `id` = the English word in snake_case.
- **`mistakes`:** only when the source itself names a typical wrong answer; otherwise omitted.
- **`repairs`** may be empty, and is `[]` in v2.

## Data contract v3 (`content/graph.json` + `content/bank/`)

v3 replaces `content.json` for the app (the v2 pack stays in the repo for the engine benchmark
and the parity tests). Built by `backend/pipeline/v3/build.py`; see `content/README.md`.

- **`graph.json`:** `version` "3.x", `languages` (prepared: de, en, tr, es), `min_questions`,
  `sources` (the **source registry**: id, name, url, license, attribution, note: the only place
  licence text lives), `levels`, `areas` (id, level, title), `concepts`, `examples`.
- **Concept:** `id` (`ccss_<code>` for school, `uni_<area>__<key>` for university), `level`
  (`school` | `high_school` | `university`), `area`, `layer`, `prereqs`, `name`, `statement`,
  `translation_status`, `source_id`, `questions` (bank size), optional `code`, `review`.
- **`bank/<concept id>.json`:** `{concept, questions: [...]}`. A question: `id`, `concept`,
  `answer`, `answer_type`, `text`, `key_terms`, `translation_status`, `source_id`, optional
  `source_ref` (imported items), `origin` (`generated` | `imported`), `review`
  (`auto` | `human`).
- **Question rules (code, `pipeline/v3/lint.py`):** text only (no figure, table or picture),
  at most 240/280/300 characters (school/high school/university) and 4 sentences, one numeric
  answer (integer, decimal, fraction; computed by code), key terms occur in the text.
- **Session pack:** `engine/session.py` = `frontend/src/content/session.ts` (parity-tested)
  turns graph + bank + start concept into the v2 content shape the engine runs on. Its entry id
  is `entry__<question id>`; `POST /translate` accepts it.

## Claims we can defend in the pitch
Only these, with these sources. The pitch teams keep their own checked lists in `pitches/IMC/edurism_imc_sources.md` and `pitches/Reply/edurism_reply_sources.md`.

**Language is part of the maths result**
- **Germany, grade-10 central maths exam (NRW, ZP10, n = 1,495):** German language skill predicted results more strongly than migration background, social status or home language. Learners with weak German averaged 37.3 points (about grade 5), learners with strong German 50.3 (about grade 3). Gürsoy, Benholz, Renk, Prediger & Büchter (2013), *Deutsch als Zweitsprache* 1, 14–24: https://wwwold.mathematik.tu-dortmund.de/~prediger/veroeff/13-MuM-ZP-DaZ_Guersoy-etal-Webversion.pdf
- **PISA 2022, Germany:** students with a migration background score 53 points lower in maths (501 vs 448); the language spoken at home is part of the explanation. Lewalter et al. (2023), Waxmann, doi:10.31244/9783830998488: https://www.pisa.tum.de/fileadmin/w00bgi/www/Berichtsbaende_und_Zusammenfassungungen/PISA-2022-zusammenfassung.pdf
- **Language can be taken out of a test item without changing the maths:** linguistic simplification of maths items helped English learners (about 0.16 SD: a small effect, grades 7–8) without changing the construct. Sato, Rabinowitz, Gallagher & Huang (2010), IES NCEE 2009-4079.
- **Language-and-maths teaching works:** an integrated language-and-maths fractions intervention had high effect sizes on conceptual understanding. Prediger & Wessel (2013), *Mathematics Education Research Journal* 25(3), 435–456.
- **University:** 50% of bachelor students in maths and natural sciences at universities drop out; 41% of international bachelor students (all subjects). DZHW (Heublein et al.), press release 17 Aug 2022: https://www.dzhw.eu/services/material/pressemitteilungen/2022_08_17_pm_dzhw_abbruch.pdf. *Not TUM figures, and newer DAAD figures (2025) show a smaller gap for internationals: see the Reply sources (U2, U10) before using 41%.*
- **Language support matters at university:** continuous language support is a key success factor for international students. DAAD, SeSaBa project, 26 Jan 2022.

**What we must not claim**
- **Translation alone does not raise scores.** In CRESST Technical Report 702 (Abedi et al., 2006), dual-language test booklets did not raise scores, though students liked them. Edurism uses the home language to **diagnose**, then the learner **retries in the class language**. Never say "translating the test helps learners score higher".

**How we build it**
- **Translating tests:** the ITC Guidelines for Translating and Adapting Tests, 2nd ed. (2017), https://www.intestcom.org/files/guideline_test_adaptation_2ed.pdf, support our approach: numbers and terms stay fixed, and every translation is checked.
- **Closest academic work:** *Mathe sicher können – multilingual* (Universität Duisburg-Essen, IfSM, and TU Dortmund) uses machine-translated diagnostic tests for newcomers. Cite it as validation of the idea, not as a competitor.
- **Method:** the adaptive diagnosis builds on Knowledge Space Theory (Doignon & Falmagne 1985; the basis of ALEKS). In v2 the gap step is the official standard statement plus one practice question, followed by the retry of the original problem. *Planned:* worked examples with labelled sub-steps (cf. Margulieux, Catrambone & Guzdial 2013); cite that paper only for this planned feature.
- **Graph:** the Math Coherence Map by Student Achievement Partners, via the Learning Commons Knowledge Graph (progressions CC0, export CC BY 4.0).

**Why not an AI tutor**
- **AI over-reliance:** Bastani et al., PNAS 2025. About 1,000 high-school students scored **17% lower** once unguarded GPT-4 was removed.
- **TUM's own AI-tutor trial** (Bassner et al. 2026): exercise scores went up, with no measurable difference in learning.

**Our own numbers**
- **Benchmark:** say *"simulated learners test the search, not the teaching."* The published numbers were measured on the v2 content pack (`backend/benchmark/results/`); the v1 results are kept for history in `backend/benchmark/results/v1/`.
- **Don't use:** Eedi (no redistribution; not a source we can use).

## Changelog
- 2026-11-28: v1.0 final decisions. Not tied to any single charity.
- 2026-11-28: Data contract detail: one file `content/content.json` with `content/schema.json`; inline math as `$…$` LaTeX; optional `answer`, `answer_type`, `attempt`, `key_terms`, `translation_status` on entries (agreed by Aditya). Existing fields unchanged.
- 2026-11-28: Region `eu-west-1` (A1) and a script-based deploy (`infra/deploy.py`, boto3), because the event AWS account allows only `eu-west-1` and denies CloudFormation/SAM and Amplify. Frontend hosting is S3 + CloudFront (BUILD_PLAN 4.6 Plan B, already allowed by T4). Details in `docs/DEPLOY.md`.
- 2026-11-28: **v2: curated content only** (decided by Aditya, the project owner). **No AI-generated maths content.** All 68 previous questions (60 seed + 8 generated `_g`) were AI-written and are removed, together with the previous entries, concept map and repair paths. Concepts now come from the expert graph (Math Coherence Map, Learning Commons Knowledge Graph v1.17.0); questions and entries come only from cited, openly licensed sources, each with a `source` object. AI is used only to translate curated text (status `machine`, checked in code). Covered topics: conditional probability, solving linear equations, area of rectangles; anything else gets an honest "We don't cover this topic yet" screen. Data contract v2.0: optional `source` object (required on all v2 content), at least 2 questions per concept, `repairs` may be empty. Updated P3, P4, P7, L2, A1, A6 and the claims list.
- 2026-11-28: v2 amendments after review (contract §7b/§7c, decided by the coordinator for the project owner). Data contract: optional root `topics` field; `translation_status.en = "human"` for sourced text, `machine` = any AI translation, always labelled "auto-translated"; everything a learner reads is translated (entries, concept names and statements, topic titles); pruning drops a concept with < 2 questions together with ancestors that no longer reach the target (no rewired edges); no orphan concepts; entries require `answer` + `answer_type`; exact licence allow-list, https only. Concept labels are our shortening of the standard text (concept `source.adapted = false`, statement verbatim). P7: concept root = official standard statement → one new practice question → retry graded against the entry's answer. P3: topic search suggests and asks to confirm, never auto-starts. L2 reworded.
- 2026-11-28: Frontend v2 (redesign UI on v2 content). `/start` uses **local topic search** (keywords and synonyms over `content.topics`, in the browser, no AI, no network); it only suggests a topic and asks to confirm, always lists all covered topics, and shows "We don't cover this topic yet" otherwise. The redesign's proposed `POST /intake` endpoint was **not adopted** (V2_CONTRACT 1.3: no new learner-triggered AI calls; no generated entries); its client stub and `VITE_INTAKE_ENABLED` were removed. P6 lists the landing page and `/start`.
- 2026-11-29: **v3: open-ended start and an AI-curated question bank** (decided by the project owner). Reverses the v2 "curated only / no intake" decisions: AI may write questions (answers computed by code, a second AI pass must agree, sampled human review), draft the university map and write labels; `POST /intake` places the learner's own problem on the graph. One merged graph: the whole Math Coherence Map plus an AI-drafted university map with bridges. Data contract v3 (graph.json + bank/, source registry). Licence text moved to `/credits`. Updated P3, P4, P6, A1, A3, A6.
