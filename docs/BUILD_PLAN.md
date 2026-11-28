# Edurism: two-person build plan

**Status:** working plan for Sat 28 Nov while the rest of the team is not here yet. It follows `docs/DECISIONS.md` and `docs/ROADMAP.md`. If this plan and `DECISIONS.md` disagree, `DECISIONS.md` wins: raise it, don't guess.

| Person | Owns | Branch | Folders you own |
|---|---|---|---|
| **Aditya** | Contracts, backend, reference engine, content pipeline, `/translate`, LLM baseline, **all of AWS**, CI | `feat/backend` | `backend/`, `content/`, `infra/`, `.github/`, `docs/DEPLOY.md` |
| **Furkan** | Frontend app, all screens, answer parser (TS), **TypeScript engine**, teacher view, RTL, accessibility | `feat/frontend` | `frontend/` |

Shared files (`README.md`, `CLAUDE.md`, `docs/DECISIONS.md`) change only in a small PR that the other person has seen. When the pedagogy lead and the others arrive, they take over content review (pedagogy) and can pick up any open part below.

---

## 0. How we work (both)

1. **Folder ownership prevents merge conflicts.** Only touch the other person's folder in a PR they review.
2. **One long-lived branch each**, PRs into `main` at every sync point (below). Small, focused commits (`feat(engine): …`, `fix(api): …`). After a sync, merge `main` back into your branch.
3. **`main` always runs.** Before opening a PR: backend `ruff check . && pytest`; frontend `npm run lint && npm run typecheck && npm test && npm run build`.
4. **Review each other's PR within 15 minutes**: read it, run it, approve or leave one clear comment. No silent merges of shared files.
5. **The frontend must work fully without the backend.** Prepared languages (de, en, tr, es), the diagnosis and both outcomes all run in the browser from static `content/`. The backend only adds on-demand translation. If AWS breaks, the demo still runs.
6. **Quality bar:** TypeScript `strict`, no `any`, ESLint + Prettier. Python 3.11, type hints, pydantic models, `ruff`. Every pure function (parser, engine, validators) has unit tests. No secrets in git, ever.
7. **Tell your Claude session** to read `CLAUDE.md`, `docs/DECISIONS.md`, `docs/ROADMAP.md` and this file, then work on **one part at a time** (section 6 has paste-ready role blocks).

### Sync points (PR into `main`)

| When | Who merges what | Why it matters |
|---|---|---|
| **S1: Sat ~12:30** | Aditya: Part A1 (contracts + seed content) | Furkan switches from local fixture to the real `content/content.json` |
| **S2: Sat 15:00** | Both: end-to-end with dummy data, `/health` live on AWS | ROADMAP milestone |
| **S3: Sat 18:00** | Aditya: Python engine + parity test. Furkan: TS engine. Parity green. Real content | ROADMAP "core done" |
| **S4: Sat 20:00** | Both: whatever is stable, deployed for user testing | User testing on a real URL |
| **S5: Sat 23:00** | Both: `/translate` wired, baseline numbers, teacher view, prod deploy | ROADMAP "all levels + cloud" |
| **Sun 03:00** | Code freeze, tag `v0.1-hackatum` | |

---

## 1. Shared contracts (agree once, then build in parallel)

These are what let us work apart. Part A1 turns them into files; until then Furkan copies the examples here into a local fixture.

### 1.1 Content files

- **One file:** `content/content.json` holding exactly the object in `DECISIONS.md` → "Data contract" (`version`, `concepts`, `questions`, `entries`, `repairs`).
- `content/schema.json`: JSON Schema (draft 2020-12) of that object. Both the pipeline (Python `jsonschema`) and the frontend loader (zod, mirrored by hand) validate against it.
- **Math in text:** any text field may contain inline LaTeX between `$…$` (e.g. `"Berechne $\\frac{1}{3} + \\frac{1}{4}$."`). The frontend renders it with KaTeX, always LTR.
- Frontend reads it from `public/content/content.json` (copied by `npm run sync-content`).
- A1 adds these three bullets to `DECISIONS.md` → "Data contract" in the same PR, with a changelog line. They add detail; they don't change the existing format.

### 1.2 Draft concept IDs (fractions → derivatives)

Use these IDs in all dummy data. The pedagogy lead may add, reorder or rename concepts later, **except the demo-critical ones in bold**.

| Layer | Concept IDs |
|---|---|
| 0 | `int_mul`, `neg_numbers`, `frac_concept` |
| 1 | `frac_equiv`, `order_ops`, `powers`, `area_rect` |
| 2 | **`frac_add`**, `frac_mul`, `frac_div`, `var_expr`, **`area_rect_word`** |
| 3 | `lin_eq`, **`alg_frac`**, `func_concept` |
| 4 | `func_linear`, `deriv_concept` |
| 5 | `deriv_power`, `deriv_sum`, `deriv_product` |
| 6 | **`deriv_quotient`** |

Demo routes:
- **Leo:** `entry_derivative` → entry concept `deriv_quotient`; true root `frac_add` (writes 1/3 + 1/4 = 2/7, mistake `add_tops_bottoms`). Repair path: `frac_add` → `alg_frac` → `deriv_quotient`, then retry.
- **Rectangle:** `entry_rectangle` → entry concept `area_rect_word`; true root: language barrier, no math gap.

### 1.3 Engine API (TypeScript and Python must match)

If a teammate's `engine.py` arrives, its maths wins and we adapt this API to it. Otherwise this is the spec.

**Hypotheses.** Let `C` = the entry concept plus all its transitive prerequisites. Roots `R = C ∪ {"none"}`. Hypotheses `H = R × {lang barrier: no, yes}`. If `think_lang == class_lang`, only `lang = no`. Prior: uniform. Hypothesis ID string: `"<root>|0"` or `"<root>|1"`, e.g. `"frac_add|0"`, `"none|1"`.

**Mastery under a hypothesis.** Concept `c` is *not mastered* if `c == root` or `root` is a transitive prerequisite of `c`. Otherwise mastered. With root `none`, everything is mastered.

**Likelihood** of a correct answer to question `q` (concept `c`) asked in `class` or `think` language:

| | asked in class language | asked in think language |
|---|---|---|
| `c` not mastered | GUESS = 0.08 | GUESS = 0.08 |
| `c` mastered, lang barrier **yes** | P_LANG = 0.30 | 1 − SLIP = 0.90 |
| `c` mastered, lang barrier **no** | 1 − SLIP = 0.90 | 1 − SLIP = 0.90 |

**Actions.** `(question_id, "class" | "think")` for every question whose concept is in `C`, **except questions listed as `exercises` in any repair step** (those stay fresh for the repair path). Each action is asked at most once. `"think"` is available only if `think_lang != class_lang` and the question has text in `think_lang` (prepared or translated).

**Next action** = maximum expected information gain: `H(posterior) − Σ_o P(o)·H(posterior | o)`, entropy in bits, `o ∈ {correct, wrong}`. Collect all actions within `1e-12` of the best, in content order (question order in `content.json`, `class` before `think`), then pick `ties[floor(rng() * ties.length)]`. **Call `rng()` exactly once per `next()` call**, even with one candidate, so both engines consume the RNG identically.

**Stop** when the top hypothesis ≥ 0.90, or 12 questions were asked, or no action is left.

**Result mapping:**
- root ≠ `none` → outcome `concept` (repair path for root; if lang barrier is also likely, show the repair in the think language and also show blocking words)
- root = `none` and lang barrier → outcome `language` (blocking words)
- root = `none`, no barrier → outcome `none` ("no gap found", go to retry)
- **Blocking words** = `key_terms` of questions answered wrong in the class language and right in the think language, plus the entry's question key terms if any.

**RNG: mulberry32**, identical in both languages. Engine RNG = `mulberry32(seed)`. Simulated learner RNG = `mulberry32(seed + 1000003)`, one call per answer: `correct = rng() < P(correct | true hypothesis)`.

```ts
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
```
```python
def mulberry32(seed: int):
    a = seed & 0xFFFFFFFF
    def imul(x, y): return (x * y) & 0xFFFFFFFF
    def rng() -> float:
        nonlocal a
        a = (a + 0x6D2B79F5) & 0xFFFFFFFF
        t = a
        t = imul(t ^ (t >> 15), t | 1)
        t = (t ^ ((t + imul(t ^ (t >> 7), t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296
    return rng
```
Both sides include a unit test: `mulberry32(42)` first 5 values match a shared list in `backend/tests/fixtures/rng_42.json`.

**TypeScript interface** (`frontend/src/engine/types.ts`). Python mirrors it in snake_case (`Engine(content, entry_id, think_lang, class_lang, seed)`, `.next()`, `.answer(ask, correct)`, `.result()`).

```ts
export type AskLang = 'class' | 'think';
export interface Ask { questionId: string; lang: AskLang }

export interface Diagnosis {
  outcome: 'concept' | 'language' | 'none';
  root: string | null;          // concept id, null when no math gap
  languageBarrier: boolean;
  confidence: number;           // posterior of the top hypothesis
  pLanguageBarrier: number;     // marginal probability
  mastered: string[];           // concept ids mastered under the top hypothesis
  blockingTermIds: string[];    // key_term ids
  questionsAsked: number;
}

export interface Engine {
  next(): Ask | null;                     // null once stopped
  answer(ask: Ask, correct: boolean): void;
  posterior(): ReadonlyMap<string, number>;
  history(): ReadonlyArray<{ ask: Ask; correct: boolean }>;
  done(): boolean;
  result(): Diagnosis;
}

export interface EngineOptions {
  entryId: string;
  thinkLang: string;   // BCP-47
  classLang: string;   // BCP-47
  seed: number;        // demo seed: 2026
  hasText?: (questionId: string, lang: string) => boolean; // includes cached translations
}
export declare function createEngine(content: Content, opts: EngineOptions): Engine;
```

**Parity trace format** (one JSON file per seed):
```json
{ "seed": 7, "entry_id": "entry_derivative", "think_lang": "en", "class_lang": "de",
  "learner": { "root": "frac_add", "lang_barrier": false },
  "steps": [ { "i": 0, "question_id": "alg_frac_2", "lang": "class", "correct": false,
               "top": "frac_add|0", "top_p": 0.143 } ],
  "result": { "outcome": "concept", "root": "frac_add", "language_barrier": false,
              "confidence": 0.93, "questions_asked": 7 } }
```
Parity passes when question IDs, langs, correctness and the result are identical, and every probability matches within `1e-9`. The 20 cases (seed, entry, langs, true learner) are fixed in `backend/tests/fixtures/parity_cases.json`, not generated.

### 1.4 Answer parser (TS in the UI, Python in the pipeline)

Trim; remove all whitespace (incl. NBSP and thin space); map `−` (U+2212) and `–` to `-`; map a decimal comma to a dot. Accept: optional sign + integer, decimal, or `a/b` with integers (`b ≠ 0`). Return an exact reduced fraction or `null` ("I couldn't read that", never "wrong"). Compare as fractions: `0,5 = 0.5 = 1/2 = 2/4`. Shared test cases in `backend/tests/fixtures/answers.json`, used by both test suites.

### 1.5 HTTP API

Base URL in the frontend: `import.meta.env.VITE_API_BASE_URL` (empty = no backend, translation turned off gracefully).

| Endpoint | Request | Response |
|---|---|---|
| `GET /health` | | `200 {"status":"ok","version":"<git sha>"}` |
| `POST /translate` | `{"question_id":"frac_add_1","lang":"uk"}` (`question_id` may also be an entry id) | `200 {"question_id","lang","text","key_terms":[{"id","text"}],"translation_status":"machine","cached":true}` |

Errors: `400` bad lang code (must match `^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$`), `404` unknown id, `422` translation failed validation, `429` throttled, `503` Bedrock unavailable. The frontend treats every error the same: fall back to the class language and keep going. Prepared languages are answered from `content.json` without Bedrock. CORS: `http://localhost:5173` plus the Amplify domain.

---

## 2. Aditya: backend, pipeline, AWS (branch `feat/backend`)

### A1. Contracts and seed content *(first, unblocks Furkan; target S1)*
- `content/schema.json` (JSON Schema of the contract) and `content/content.json`: all ~21 concept IDs from 1.2 with `prereqs` and `layer`; **hand-written** questions for the two demo routes only (≈3 per concept on `frac_add → alg_frac → deriv_quotient` and `area_rect → area_rect_word`), both entries, the `frac_add` repair path. Text in `de` and `en` at least; `tr` for the rectangle route.
- `translation_status`: set `human` only for text a human actually wrote or checked; anything else is `machine`.
- `backend/pipeline/validate.py`: schema check + referential checks (prereqs exist, no cycles, every question's concept exists, repair exercises exist, answers parse) + sympy check that the stored answer equals itself in every language (numbers in each language's text match the source's).
- `backend/tests/fixtures/answers.json`, `rng_42.json`. Python `answer.py` parser + tests.
- Add the content bullets to `DECISIONS.md` (section 1.1). **PR → main, tell Furkan.**
- *Done when:* `python -m pipeline.validate content/content.json` passes and Furkan can load the file.

### A2. Backend scaffold
- `backend/app/`: `main.py` (FastAPI + `handler = Mangum(app)`), `config.py` (pydantic-settings: `AWS_REGION`, `BEDROCK_MODEL_ID`, `TRANSLATIONS_TABLE`, `ALLOWED_ORIGINS`, `CONTENT_PATH`), `routes/health.py`, `routes/translate.py` (stubbed: prepared langs from content, otherwise 503 for now), `content_store.py` (loads + indexes content once).
- `requirements.txt` (runtime, kept small: fastapi, mangum, pydantic, pydantic-settings) and `requirements-dev.txt` (pytest, httpx, ruff, sympy, jsonschema). `pyproject.toml` with ruff + pytest config. `backend/.env.example`.
- `.github/workflows/ci.yml`: backend job (ruff, pytest); frontend job (lint, typecheck, test, build) guarded by `if: hashFiles('frontend/package.json') != ''`.
- *Done when:* `uvicorn app.main:app --reload` → `/health` 200; `pytest` green; CI green.

### A3. AWS foundation *(do it early to remove risk; target S2)*. Details in section 4.
- Credentials work, Bedrock smoke test passes, SAM stack deployed, `/health` answers on the API Gateway URL. Frontend placeholder on Amplify.
- *Done when:* Furkan can open a public URL and `curl <api>/health` returns 200.

### A4. Python reference engine + simulator *(target S3)*
- `backend/engine/engine.py` exactly per 1.3 (or the teammate's `engine.py` adapted to that API), `rng.py`, `simulate.py` (simulated learner from a true hypothesis).
- `backend/engine/trace.py`: run a parity case → trace JSON.
- `backend/tests/test_engine.py`: Leo with the demo seed → `frac_add`; rectangle → language outcome; stops ≤ 12; posterior sums to 1.
- `backend/tests/fixtures/parity_cases.json` (20 cases) and `backend/tests/test_parity.py`: runs `npx tsx frontend/scripts/export-traces.ts <cases> <outdir>` (Furkan writes that script in F6) and compares with Python traces. Skip with a clear message if Node isn't installed.
- `backend/benchmark/benchmark.py`: 500 simulated learners → accuracy (root and lang), mean questions asked. Results in `backend/benchmark/results/engine.json`.
- *Done when:* engine tests green; parity green once F6 lands.

### A5. Content pipeline (Bedrock) *(target S3 for the full map)*
- `backend/pipeline/bedrock.py`: one `converse_structured(prompt, json_schema)` helper using the Bedrock **Converse API with a forced tool** (`toolChoice` = the one tool, `inputSchema` = our schema), retries with backoff, logs tokens.
- `generate_questions.py`: per concept, 3 questions in English with `answer`, `answer_type`, `key_terms`, `mistakes` and a `solution_expr` (sympy expression). Validation: sympy evaluates `solution_expr` and it must equal `answer`; reject otherwise. `solution_expr` stays in `backend/pipeline/out/` (not in `content/`, so no contract change).
- `translate_content.py`: de/tr/es versions; validation: same numbers in the text, same key-term IDs, answer unchanged. Status `machine` until a human checks it.
- `build_content.py`: merges hand-written demo content (wins) + generated content → `content/content.json` → runs `validate.py`. Hand-written demo questions are never overwritten.
- *Done when:* ~21 concepts, ~60 questions in de/en/tr/es, validation green, PR merged at S3.

### A6. `/translate` live *(target S5)*
- DynamoDB cache (key `"{id}#{lang}"`) → hit returns `cached: true`. Miss → Bedrock structured output (`text`, `key_terms`) → validate (schema; numbers in text identical to source; every key-term id present; no answer leaked that wasn't in the source) → one retry → store → return. Fail → `422`.
- Tests with a stubbed Bedrock client (no network in tests): cache hit, cache miss, validation reject, bad lang, unknown id.
- *Done when:* a new language (e.g. `uk`) works end to end from the deployed frontend, and the second call is a cache hit.

### A7. LLM baseline *(target S5)*
- `backend/benchmark/llm_baseline.py`: same simulated learners and question bank (60 learners, fixed seeds). The LLM acts as the diagnoser: each turn returns structured `{"action":"ask","question_id","lang"}` or `{"action":"final","root","language_barrier"}`, max 12 turns. Bedrock by default, OpenRouter via a flag (`OPENROUTER_API_KEY` from `.env`).
- Output `backend/benchmark/results/baseline_<model>.json` + `results/comparison.md`: accuracy (root, lang), questions asked, LLM calls, input/output tokens, p50/p95 latency, cost (price table in a config dict, with the date the prices were checked). Our engine: 0 calls, browser latency, €0.
- Report the numbers as they come out. Don't tune the baseline prompt to lose.

### A8. Production wiring + hardening *(S4–S5)*
- Amplify hosting on `main` with `VITE_API_BASE_URL`, SPA rewrites, custom headers. API throttling, Lambda reserved concurrency, budget alarm.
- `docs/DEPLOY.md` and README "Run locally" / "Deploy" filled in with exact commands that worked.
- *Done when:* `main` auto-deploys and the prod URL runs both demo flows.

### A9. Freeze support *(Sun 01:00–03:00)*
- Extra only if all else is done: `POST /generate-map` (syllabus text → concept map draft, validated).
- Tag `v0.1-hackatum`, confirm prod matches the tag, record which features are live vs. mocked in README.

---

## 3. Furkan: frontend + TypeScript engine (branch `feat/frontend`)

### F1. Scaffold *(start immediately)*
- `frontend/`: Vite + React + TypeScript (`strict`) + Tailwind + KaTeX + react-router + zod + vitest + ESLint + Prettier. Scripts: `dev`, `build`, `preview`, `lint`, `typecheck`, `test`, `sync-content` (copies `../content/*` → `public/content/`, runs before `dev` and `build`; `public/content/` is gitignored).
- Tailwind theme: **one palette** defined once (`primary`, `surface`, `ink`, `success`, `warn`, `focus`), Noto Sans (+ Noto Sans Arabic/Hebrew for RTL).
- `src/content/types.ts` (contract types), `src/content/schema.ts` (zod mirror of `content/schema.json`), `src/content/load.ts` (fetch `/content/content.json`, validate, index by id). Until S1: a local fixture following section 1 exactly.
- `src/i18n/`: `t(key)` hook, `locales/{en,de,tr,es}.json`. **No hard-coded UI strings.** UI falls back to English for other languages.
- *Done when:* `npm run dev` shows an app shell; lint/typecheck/test/build all pass.

### F2. Answer parser
- `src/lib/answer.ts` per 1.4 with a tiny `Fraction` type (bigint or reduced ints). Tests over `answers.json` from A1 (inline copy until S1).
- `components/AnswerInput.tsx`: `inputmode="decimal"`, clear "I couldn't read that" message, never says "wrong" on a parse error.

### F3. App flow + mock engine
- `src/engine/types.ts` exactly as in 1.3; `src/engine/mock.ts` (scripted: Leo → `frac_add`, rectangle → language) behind the same `createEngine` signature, so swapping to the real engine is a one-line change.
- `src/state/session.tsx`: session context + reducer; state lives in memory and `sessionStorage` only (no personal data, no accounts).
- Routes: `/` onboarding · `/exercise` · `/diagnosis` · `/reflect` · `/result` · `/repair` · `/words` · `/retry` · `/teacher`.

### F4. Screens part 1 *(target S2)*
- **Onboarding:** "Which language do you think in?" and "Which language is your class in?" with `components/LanguagePicker.tsx`: searchable, names via `Intl.DisplayNames` (in the UI language and in the language's own name), keyboard navigable (combobox ARIA pattern). Default class language `de`. Entry choice: Leo's derivative / rectangle problem (no persona names forced on the learner).
- **Entry exercise** (failed attempt shown, learner's wrong answer), **diagnosis question** (one per screen, progress dots, KaTeX via `components/MathText.tsx` that splits `$…$`, math in `dir="ltr"`), **reflection** ("Where do you think it broke?", pick a concept or "not sure").

### F5. Screens part 2 *(target S2: end-to-end with mock engine)*
- **Result map:** `components/ConceptMap.tsx` (React Flow, or custom SVG if React Flow is heavy on mobile). Layers top-to-bottom, root highlighted, mastered marked, text alternative list for screen readers.
- **Repair path:** 3–5 steps, worked example + 2 exercises each, learner solves every step (checked with the parser).
- **Blocking words:** term, translation, short hint; then retry in the class language.
- **Retry:** original exercise again, encouraging copy ("your next step"), never "X years behind".
- *Done when:* both demo flows click through on 375px and 1280px widths with the mock engine.

### F6. TypeScript engine *(after A4's Python engine; target S3)*
- `src/engine/rng.ts`, `src/engine/engine.ts`, `src/engine/simulate.ts` per 1.3; port line by line from `backend/engine/engine.py` so they stay identical. Same summation order for normalisation.
- `frontend/scripts/export-traces.ts` (run with `npx tsx`): reads `parity_cases.json`, writes one trace per case. Aditya's `test_parity.py` calls it.
- Unit tests: rng fixture, Leo → `frac_add` with seed 2026, rectangle → language, stop rule.
- Swap mock → real engine. Keep `mock.ts` as Plan B (walk down the map), selectable with `?engine=mock`.
- *Done when:* parity green; demo seed gives the expected outcomes in the browser.

### F7. Teacher view *(target S5)*
- Simulates a class of 24 learners in the browser with the TS engine + simulator (fixed seed): root-concept heatmap on the map, % language barrier, "what to reteach first". Clearly labelled **"Sample data"**. No real learner data anywhere.

### F8. Translation, RTL, accessibility, offline *(S4–S5)*
- `src/api/translate.ts`: `fetch` with 8 s timeout, `localStorage` cache, concurrency limit 4. After onboarding, if the think language is not prepared, prefetch translations for the entry's questions so the engine can offer "think" actions. Label machine text **"auto-translated"**. Any error → quiet fallback.
- RTL: `dir="rtl"` on text blocks for Arabic/Persian/Urdu/Hebrew scripts, math stays LTR. Test with `ar`.
- Accessibility pass: semantic HTML, visible focus, labels, 44px tap targets, contrast AA, works with keyboard only.
- Optional: PWA (`vite-plugin-pwa`) so it works offline after first load.

### F9. Freeze support *(Sun 01:00–03:00)*
- Demo mode `?demo=1` (seed 2026, pre-filled languages) for the pitch and the backup video. Final mobile polish. No new features after 03:00.

---

## 4. AWS: everything Aditya needs

> **Update 2026-11-28 (account facts changed):** the event AWS account allows only **`eu-west-1`**, names must
> start with `team14-`, and CloudFormation/SAM and Amplify are denied. So the API and the frontend are deployed by
> a boto3 script, `python infra/deploy.py all`, and the frontend is hosted on **S3 + CloudFront** (4.6 Plan B).
> Bedrock model: `eu.anthropic.claude-haiku-5-5`. Current steps: `docs/DEPLOY.md`; freeze steps: `docs/FREEZE.md`.
> The text below is the original plan, kept as written.

All in **`eu-central-1`**. Infra as code in `infra/template.yaml` (AWS SAM) so it can be rebuilt in minutes.

### 4.1 Access (first 20 minutes)
1. Install AWS CLI v2 and SAM CLI. Configure the Reply-provided credentials: `aws configure --profile edurism` (region `eu-central-1`), then `aws sts get-caller-identity --profile edurism`. If they are temporary (session token), put all three values in the profile and re-check when they expire.
2. Check what the credentials may do: create Lambda, IAM role, API Gateway, DynamoDB, CloudFormation, Amplify. If IAM role creation is blocked, ask Reply for a pre-made Lambda role ARN and pass it to SAM (`Role:` instead of `Policies:`). If Lambda is blocked entirely, use Plan B (4.6).
3. **Bedrock model access:** Console → Bedrock → Model access → make sure a Claude model is enabled in `eu-central-1`. Use the **EU cross-region inference profile ID** (starts with `eu.`) as `BEDROCK_MODEL_ID`; copy the exact ID from the console, don't guess it.
4. `backend/scripts/bedrock_smoke.py`: one `converse` call with a forced tool returning `{"ok": true}`. Run it before writing any pipeline code.

### 4.2 Stack (`infra/template.yaml`)
- **DynamoDB** `TranslationsTable`: partition key `pk` (string), on-demand billing.
- **Lambda** `ApiFunction`: Python 3.11, handler `app.main.handler`, 1024 MB, timeout 29 s, env vars `BEDROCK_MODEL_ID`, `TRANSLATIONS_TABLE`, `ALLOWED_ORIGINS`, `CONTENT_PATH`. Policies: `DynamoDBCrudPolicy` on the table, and `bedrock:InvokeModel` (it also authorises the Converse API; there is no `bedrock:Converse` IAM action) on the inference profile and the foundation models it routes to. **Reserved concurrency 5** (cost and abuse cap).
- **HTTP API** (API Gateway v2) with CORS (`ALLOWED_ORIGINS`) and stage throttling (rate 10/s, burst 20).
- **Outputs:** `ApiUrl`.
- No secrets in the stack: Bedrock goes through the Lambda role. The OpenRouter key is used only locally for the baseline.

### 4.3 Build and deploy the backend
- **Content in the package:** `infra/build.sh` copies `content/content.json` into `backend/app/_content/` (gitignored) before `sam build`.
- **Windows gotcha:** `pydantic_core` is a compiled wheel. Build Linux wheels: `sam build --use-container` (needs Docker), **or** without Docker:
  `pip install -r backend/requirements.txt --platform manylinux2014_x86_64 --only-binary=:all: --python-version 3.11 -t <build dir>` and deploy that directory. Keep sympy out of the Lambda requirements (it's only used by the pipeline).
- First deploy: `sam deploy --guided --profile edurism` (stack `edurism-api`, region `eu-central-1`, save to `samconfig.toml`). After that: `sam build && sam deploy`.
- Smoke test: `curl <ApiUrl>/health` and `curl -X POST <ApiUrl>/translate -H "content-type: application/json" -d '{"question_id":"frac_add_1","lang":"de"}'`.

### 4.4 Frontend hosting (AWS Amplify Hosting)
- **Preferred:** connect GitHub `eduriism/edurism`, branch `main`, monorepo app root `frontend`. This needs the Amplify GitHub app on the org; if you don't have org admin, use **manual deploy** (`npm run build`, zip `frontend/dist`, upload in the console) until it's sorted.
- `amplify.yml`: `npm ci` → `npm run sync-content` → `npm run build`; artifacts `frontend/dist`.
- Env var `VITE_API_BASE_URL=<ApiUrl>`. Add the Amplify domain to the Lambda's `ALLOWED_ORIGINS` and redeploy.
- Rewrite rule for the SPA: source `</^[^.]+$|\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json)$)([^.]+$)/>` → `/index.html`, type `200`.
- Security headers via `customHttp.yml`: `Content-Security-Policy` (self + API URL), `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`.

### 4.5 Running costs and safety
- AWS Budgets alarm at $20 to the team email. Lambda reserved concurrency + API throttling cap Bedrock spend; the translation cache means each (question, language) pair is paid for once.
- CloudWatch: log one structured line per request (`route`, `status`, `cached`, `latency_ms`, `tokens`) and never log learner answers.
- After the hackathon: `sam delete --stack-name edurism-api` and remove the Amplify app, unless we continue.

### 4.6 Plan B
- Backend can't go on Lambda → the app still works without it (section 0, rule 5). Turn off on-demand translation and say so honestly in the pitch.
- Amplify blocked → S3 static website + CloudFront, or Vercel (`DECISIONS.md` T4).

---

## 5. Timeline at a glance

| Time | Aditya | Furkan |
|---|---|---|
| now → 12:30 | **A1** contracts + seed content → **S1** | **F1** scaffold, **F2** parser |
| 12:30 → 15:00 | **A2** backend scaffold + CI, **A3** AWS foundation | **F3** flow + mock engine, **F4**, **F5** → **S2** |
| 15:00 → 18:00 | **A4** Python engine + parity, **A5** pipeline (full content) | **F6** TS engine (starts once A4's engine is pushed, ~16:30) → **S3** |
| 18:00 → 20:00 | Deploy for testing (part of **A8**) | Polish from first run-throughs |
| 20:00 → 21:00 | **User testing together** (5–8 people, quotes into `docs/TESTING.md`) | |
| 21:00 → 23:00 | **A6** `/translate`, **A7** baseline, **A8** | **F7** teacher view, **F8** → **S5** |
| 23:00 → 03:00 | **A9**, bug fixes | **F9**, bug fixes |
| 03:00 | Freeze, tag, backup video (both) | |

**If behind, cut in this order** (ROADMAP): live map generation → on-demand translation → teacher-view polish → RTL. **Never cut:** both outcomes, the retry, user testing.

---

## 6. Paste-ready role blocks for your Claude Code sessions

Paste the main prompt from `docs/KICKOFF_PROMPT.md`, then **one** of these blocks instead of the original role block.

**Aditya**
```text
My role is: BACKEND + AWS (two-person plan). Branch: feat/backend.
Read docs/BUILD_PLAN.md fully. I own backend/, content/, infra/, .github/ and docs/DEPLOY.md.
Do my parts in order: A1 → A2 → A3 → A4 → A5 → A6 → A7 → A8 → A9. Follow section 1 (shared contracts)
exactly and section 4 for AWS. Do one part at a time: restate it, list the files, build it, test it,
tell me plainly what works / what is mocked / what is untested, then commit. Do not touch frontend/
except to read it. Ask before changing shared files or the content format.
```

**Furkan**
```text
My role is: FRONTEND + TYPESCRIPT ENGINE (two-person plan). Branch: feat/frontend.
Read docs/BUILD_PLAN.md fully. I own frontend/.
Do my parts in order: F1 → F2 → F3 → F4 → F5 → F6 → F7 → F8 → F9. Follow section 1 (shared contracts)
exactly: the engine API, the content contract, the answer parser and the HTTP API. Until content/content.json
lands on main, use a local fixture that follows the contract exactly. Port the engine from
backend/engine/engine.py once it is on main. Do one part at a time: restate it, list the files, build it,
test it on 375px and 1280px widths, tell me plainly what works / what is mocked / what is untested,
then commit. Do not touch backend/ or content/ except to read them. Ask before changing shared files.
```
