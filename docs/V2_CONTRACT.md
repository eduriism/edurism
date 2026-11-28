# Edurism v2 build contract (historical build doc; the rules in sections 1-7d are still binding)

> Written by the coordinator during the v2 build on 2026-11-28. Agent names (B1-B5, R1/R2) and the ownership table in section 7 describe that build; the RULES and the data-contract amendments (sections 1-6, 7b, 7c, 7d) still apply. docs/DECISIONS.md "Data contract" is the authoritative contract; if they ever disagree, DECISIONS.md wins.


Decided by the project owner (Aditya) on Sat 28 Nov 2026, ~5 h before the 03:00 code freeze.

## 1. Product rules (non-negotiable)
1. **No AI-generated maths content.** All 68 current questions (60 seed + 8 `_g`) were AI-written and are REMOVED, together with the current entries and repairs. No agent writes, paraphrases or "improves" questions, answers, entries or explanations.
2. **Every question and entry comes from a cited, openly licensed source** and carries a `source` object (section 4). Every concept comes from the expert prerequisite graph (section 3).
3. **AI is allowed only for:** translating curated text into other languages (with the existing code checks; status `machine`), and nothing else in v2. No new learner-triggered AI calls (topic search is keyword/synonym matching, no LLM).
4. **Honest coverage:** the app states exactly which topics it covers. Anything else gets a clear "We don't cover this topic yet" screen that lists what IS covered. Never show random or unrelated sums.
5. **The language barrier stays the core:** "Which language do you think in?" + "Which language is your class in?" stay first; the diagnosis still separates "maths gap" from "language barrier"; key terms (blocking words) and the retry in the class language stay.
6. Answers are typed numbers only: integer, decimal or fraction (DECISIONS P5). Only pick source items whose answer is a single number/fraction. Multiple-choice-only items are out.
7. Answers: use the source's answer key when available. Otherwise compute it and verify it in code (sympy / exact fractions), and set `source.adapted = true` with `source.note = "answer computed and verified by code"`. Never guess.
8. If an item had to be changed (e.g. a multi-part problem reduced to one part, units removed from the answer), set `adapted: true` and describe the change in `note`. Keep the wording otherwise verbatim.

## 2. Licences
- **Allowed:** CC0, CC BY 4.0 (and 3.0), CC BY-SA 4.0 (keep such items clearly marked; SA applies to them), MIT, US public domain.
- **Not allowed:** anything NC or ND; OpenStax (CC BY-NC-SA + explicit "no LLM ingestion" clause — conflicts with our AI translation); Eedi (no redistribution); Khan Academy; CK-12; PISA/TIMSS (permission needed); ASSISTments; the MATH/AoPS dataset (DMCA history). Illustrative Mathematics **v.360 is CC BY-NC → not allowed**; IM **first edition / "IM K–12 Math" (2019–21) is CC BY 4.0 → allowed** (verify per page).
- Every source page used must be one the agent actually opened. Record URL + licence exactly.

## 3. Expert prerequisite graph
- Source: **Learning Commons Knowledge Graph v1.17.0 — Math Coherence Map** (Student Achievement Partners; progressions CC0, KG export CC BY 4.0; standards text "Common Core State Standards", CC BY 4.0 via Common Good Learning Tools). Docs: https://docs.learningcommons.org/knowledge-graph/datasets/math-coherence-map
- Raw extracts already downloaded (scratchpad, NOT durable — copy what you use into the repo):
  `<scratch>/kg/ (not in the repo; the filtered subset used is content/sources/coherence_map_subset.jsonl) cm_nodes.jsonl` (406 standards) and `.../kg/lp_rels.jsonl` (1,041 edges: `buildsTowards` = directional "supports success in", `relatesTo` = non-directional).
  If missing, re-download from https://cdn.learningcommons.org/knowledge-graph/v1.17.0/exports/ (nodes.jsonl, relationships.jsonl; large).
- **Only `buildsTowards` edges become `prereqs`.** Never add an edge that is not in the data. Say "builds towards" in UI/docs, not "strict prerequisite".
- **Concept id** = `ccss_` + statementCode lowercased with every non-alphanumeric run replaced by `_`. Examples: `7.SP.C.5` → `ccss_7_sp_c_5`; `HSS-CP.A.3` → `ccss_hss_cp_a_3`; `8.EE.C.7.b` → `ccss_8_ee_c_7_b`.
- Concept `name` (en): a short label (max ~8 words) faithful to the standard's official text or its cluster heading; set `source.note = "label shortened from the standard text"`. The full official statement goes into `source.statement`.

## 4. Data contract additions (content/content.json, version "2.0")
Optional `source` object on concepts, questions and entries (the validator REQUIRES it on every question and entry, and on every concept in v2 content):
```json
"source": {
  "name": "Illustrative Mathematics, Grade 7, Unit 8, Lesson 5, Practice Problem 2",
  "url": "https://...",                 // page actually opened
  "license": "CC BY 4.0",               // exact
  "attribution": "© Illustrative Mathematics, CC BY 4.0",   // optional
  "code": "7.SP.C.7",                   // optional: standard code (concepts: required)
  "statement": "Develop a probability model ...",           // optional: official standard text (concepts)
  "adapted": false,                     // true if anything was changed
  "note": "..."                         // optional: what was changed / how the answer was obtained
}
```
- Everything else in the contract stays (DECISIONS.md "Data contract"): concepts {id, layer, prereqs, name}, questions {id, concept, answer, answer_type, text, translation_status, key_terms?, mistakes?}, entries {id, persona, concept, class_language, text, answer?, answer_type?, attempt?, key_terms?, translation_status?}, repairs (v2: `[]`).
- `text` / `name`: `en` is the source language. `de`, `tr`, `es` are added by the existing translation pipeline (AI, status `machine`).
- `key_terms` (0–3 per item): subject words that literally occur in the source text (e.g. "probability", "area"); id = English word in snake_case. Picking them is annotation, not writing.
- `mistakes`: only if the source itself names a typical wrong answer. Otherwise omit (optional field).
- `layer` = longest path from a root in the selected subgraph (0 = no prereqs).
- A concept needs **≥ 2 questions** to stay in the pack. Concepts with fewer are dropped and their prereq edges rewired transitively (only through edges that exist in the data).

## 5. Covered topics in v2 (the "entries" = the complex problems a learner can bring)
| Entry id | Target concept | Topic (en) | Search aliases (en, extend in de/tr/es) |
|---|---|---|---|
| `entry_cond_prob` | `ccss_hss_cp_a_3` (or `ccss_hss_cp_b_6` if A.3 lacks items) | Conditional probability | conditional probability, P(A given B), P(A\|B), probability given, two-way table, dependent events |
| `entry_linear_eq` | `ccss_8_ee_c_7_b` | Solving linear equations | linear equation, solve for x, equation, unknown, rearrange, balance |
| `entry_area_rect` | `ccss_3_md_c_7_b` | Area of rectangles (word problems) | area, rectangle, length times width, square metres, garden, floor |
Graph agent verifies these codes exist; if one doesn't, it reports the closest existing code to the coordinator.
Each entry = one sourced problem at the target standard (with a numeric answer) + `persona: "learner"`, `class_language: "de"` (demo default; the learner's choice overrides at runtime).

## 6. Staging files (handover between agents, committed on their branches)
- Graph agent → `content/sources/graph.json`:
  `{"source": {...KG attribution...}, "topics": [{"entry_id","target","title_en","aliases_en":[...]}], "concepts": [{"id","code","name_en","statement","layer","prereqs":[ids],"source":{...}}], "edges_used": [[from_id,to_id], ...]}` plus `content/sources/README.md` (how it was extracted, exact counts).
- Questions agent → `content/sources/questions.json`:
  `{"questions": [{"id","concept","text_en","answer","answer_type","key_terms":[{"id","text_en"}],"mistakes":[...optional],"source":{...}}], "entries": [{"id","concept","persona","class_language","text_en","answer","answer_type","key_terms":[...],"source":{...}}]}`.
  Question id = `<concept id>_<n>` (n = 1..), lowercase snake_case. n need not be contiguous: pruned items keep their ids (e.g. `ccss_7_ee_a_1_2`, `_3` without `_1`), because cached translations and the frontend key on them.
- Backend/content agent assembles `content/content.json` from both (plus translations), validates, and owns everything that reads content.

## 7. Ownership (one branch + worktree per builder; never edit another agent's files)
| Agent | Branch / worktree | Owns |
|---|---|---|
| B1 Graph | feat/v2-graph — edurism-wt/v2-graph | content/sources/graph.json, content/sources/README.md, backend/scripts/extract_graph.py (+ test) |
| B2 Questions | feat/v2-questions — edurism-wt/v2-questions | content/sources/questions.json, content/sources/QUESTIONS.md (per-source licence table + item list) |
| B3 Backend/content | feat/v2-backend — edurism-wt/v2-backend | content/schema.json, content/content.json (assembly, LATER), backend/pipeline/** (validate.py: `source` rules; build script for v2), backend/app/** if needed, backend/tests/**, backend/benchmark/results (re-run), infra/deploy.py + infra/smoke.py (smoke ids only) |
| B4 Frontend | feat/v2-frontend — edurism-wt/v2-frontend | frontend/** |
| B5 Pitch/docs | feat/v2-docs — edurism-wt/v2-docs | README.md, docs/PITCH.md (new), docs/PRODUCT.md, docs/DECISIONS.md (incl. Data contract section: add `source`), CLAUDE.md, content/SOURCES.md (credits page) |

## 7b. Amendments after reviewer R1, round 1 (binding)
1. **Topics live in content.json.** New optional root field
   `"topics": [{"entry_id": "...", "title": {"en": "...", "de": "...", ...}, "aliases": {"en": ["..."], "de": ["..."], ...}}]`.
   B3: schema + validate.py (`entry_id` must exist) + build from graph.json + translate title/aliases (status machine). B4: zod/types + use it for search and the covered-topics list (keep `topicSynonyms.ts` only as an extra fallback). B5: document in DECISIONS "Data contract".
2. **Translate everything a learner reads:** entries (text + key terms) and concept names and topic titles, not only questions (`translate_content.py` currently only does questions). Same checks; status `machine`.
3. **`translation_status.en = "human"`** for sourced English text (it was written by the source's authors). Machine translations stay `machine`.
4. **Pruning rule (no invented edges, ever):** a concept with < 2 sourced questions is dropped TOGETHER with every ancestor that no longer reaches the topic target through kept concepts. No transitive "rewired" edges.
5. Concept `source.adapted = false` (statement verbatim; only the short label is ours). The docs must say honestly: "short labels are shortened from the official standard text; the full official statement is shown". Never claim the labels are verbatim.
6. **Entries must carry `answer` + `answer_type`** in v2. Drop `ccss_hss_cp_b_6` unless an entry targets it (no orphan concepts: every v2 concept must lie on some entry's route).
7. **Licence strings allowed in v2:** `CC0`, `CC0 1.0`, `CC BY 3.0`, `CC BY 4.0`, `CC BY-SA 4.0`, `MIT`, `Public Domain`, `US Public Domain`. Also banned: tasks.illustrativemathematics.org (IM Tasks), EngageNY/Eureka Math. https URLs only.
8. Content hazards (B2): currency as `\$`; no figure/graph/table-dependent items unless the data is reproduced in text (`adapted: true`); percent answers converted to decimal/fraction with the question asking for that form (`adapted`); no thousands separators; an entry must not duplicate a question; a key-term id has the same en text everywhere.
9. Engine parity: entries now carry `key_terms`, `answer`, `answer_type`, `source`. B4 adds them to zod/types and mirrors Python's blocking-terms logic (entry key terms count as blocking words); B3 extends the parity comparison with `blocking_term_ids` and adds `fixtures/parity_cases_v2.json` for the real-content variant.

## 7c. Amendments after reviewer R2, round 1 (binding; coordinator decisions)
1. **Repair screen (decided):** gap concept name → **official standard statement** ("what this step means": shown in the learner's think language if a translation exists, else the class language, else English; always with "Official standard (Common Core)" credit, `lang` attribute set, "auto-translated" when machine; the English original one click away) → **one NEW practice question from that concept** (prefer a question not asked at all; else one not asked in the class language; else one answered wrong; never invent one; if none exists, skip straight to the retry) → **retry of the original entry problem, graded against `entry.answer`** (no longer against the concept's first question). B3 translates concept `source.statement` too (machine). DECISIONS P7 says exactly this.
2. **"Auto-translated" label also for shipped content:** any text whose `translation_status[lang] === "machine"` (questions, entries, concept names/statements, key terms, topic titles) shows "auto-translated" — not only runtime `/translate` results.
3. **Flowchart colours (decided):** per concept from the learner's actual answers — green ✓ = every answer on it correct; red ✗ = at least one wrong; grey = not asked (inferred). The diagnosed gap (root) is marked separately (icon + "your next step" text). Per-node language badge when an item was wrong in the class language but right in the think language. Colour is never the only signal; the screen-reader list carries the same info. Labels must not be cut mid-word; the full name/statement is available on focus/click.
4. **Topic search (decided):** suggests, never auto-starts ("Closest topic we cover: … — is this what you need?"). All covered topics are always listed as buttons (learners whose language has no aliases can still pick). Normalise case, diacritics, Turkish İ/ı, punctuation like `P(A|B)`. Overly generic aliases ("equation", "area", "probability") may suggest a topic but the confirmation text must name the exact covered topic.
5. **Footer credit:** use the Knowledge Graph `attributionStatement` verbatim plus CCSS notice; per-item credits as in §4 (name, licence, link, "adapted: note", "auto-translated from English").
6. Frontend nits: bump session storage key to v2; `scripts/sync-content.mjs` must not copy `content/sources/`; update `demo/demo.ts` comments/flow for v2.
7. **Node in Git Bash:** prepend `/c/Users/Aditya/AppData/Local/Temp/claude/2f30665e11a552b1/056d018d-ccbb-4497-821d-804bc0d11767/scratchpad/node22/node-v22.23.5-win-x64` (the `/c/...` form — a `C:/...` entry breaks PATH on the colon) and check `node -v` prints v22. Prettier locally: `npx prettier --check --end-of-line auto .` (CRLF checkout).
8. DECISIONS wording: `machine` = AI translation (shipped pipeline or on-demand), always labelled; `en` = source text (`human`). L2: "Prepared (shipped): English (source), German, Turkish, Spanish (machine, not yet reviewed)".

## 7d. Amendment after R2 round 2 (binding) — where translated concept text lives
- `concepts[].statement?: LocalizedText` — the official standard statement per language; `statement.en` MUST equal `source.statement` verbatim; de/tr/es are machine translations.
- `concepts[].translation_status?: {lang: status}` — covers BOTH `name` and `statement` (en = "human" for the statement source... the short label is ours, so set en = "human" only meaning "not machine-translated").
- `topics[].translation_status?: {lang: status}` — covers `title` and `aliases`.
- `source.statement` stays a plain English string (the citation record). B3: schema + validator (statement.en == source.statement; statuses present for every language present) + build/translate. B4: types/zod + use `statement[lang]` with the auto-translated label from `translation_status`. B5: document in DECISIONS "Data contract".

## 8. Engineering rules
- Windows 11, Git Bash. Python venv only in the main checkout: `C:/Users/Aditya/Desktop/edurism/backend/.venv/Scripts/python` (+ ruff); run from YOUR worktree's backend/. Node: prepend `C:/Users/Aditya/AppData/Local/Temp/claude/2f30665e11a552b1/056d018d-ccbb-4497-821d-804bc0d11767/scratchpad/node22/node-v22.23.5-win-x64` to PATH for npm/npx (system Node 20.12 is too old). Run `npm ci` in a fresh worktree's frontend/.
- Python 3.11 target, ruff E,F,W,I,UP,B,SIM, line length 100. No network in tests. No AWS changes (the coordinator deploys). Bedrock use only for translation (B3), profile `edurism`, region eu-west-1, model eu.anthropic.claude-haiku-5-5.
- Commit on your own branch in small logical commits (progress must survive interruptions). Never push, merge, open PRs or deploy. **No Co-Authored-By trailers.** Leave the tree clean.
- Report: branch + commits, files, test counts, decisions, open issues, anything another agent must know.
