# Edurism: engine, answer parser and API specification

The technical contracts the TypeScript and Python code share: content files, the engine API and its parity trace,
the answer parser, and the HTTP API. If this file and [`DECISIONS.md`](DECISIONS.md) disagree, `DECISIONS.md` wins.
(The file keeps its name and section numbers, 1.1 to 1.5, because code comments cite them, e.g. "BUILD_PLAN 1.3".)

## 1. Shared contracts

### 1.1 Content files

- **What the app reads (v3):** `content/graph.json` (concept graph, source registry, examples) and `content/bank/<concept id>.json` (the question bank). Format: `DECISIONS.md` → "Data contract v3". Built by `backend/pipeline/v3/build.py`.
- **The v2 pack:** `content/content.json` (`version`, `concepts`, `questions`, `entries`, `repairs`; `DECISIONS.md` → "Data contract"). Kept for the engine benchmark and the parity tests. `engine/session.py` (and `frontend/src/content/session.ts`) turn graph + bank + a start concept into this shape, which is what the engine runs on.
- `content/schema.json`: JSON Schema (draft 2020-12) of the v2 object. The pipeline (Python `jsonschema`) and the frontend loader (zod, mirrored by hand) validate against it.
- **Math in text:** any text field may contain inline LaTeX between `$…$` (e.g. `"Berechne $\\frac{1}{3} + \\frac{1}{4}$."`). The frontend renders it with KaTeX, always LTR.
- The frontend reads the content from `public/content/` (copied by `npm run sync-content`).

### 1.2 Fixture concept IDs (test data only)

The concept IDs of the frontend test fixture (`frontend/src/content/fixture/`). The real content uses `ccss_<code>` ids (school and high school) and `uni_<area>__<key>` ids (university); see `DECISIONS.md`.

| Layer | Concept IDs |
|---|---|
| 0 | `int_mul`, `neg_numbers`, `frac_concept` |
| 1 | `frac_equiv`, `order_ops`, `powers`, `area_rect` |
| 2 | **`frac_add`**, `frac_mul`, `frac_div`, `var_expr`, **`area_rect_word`** |
| 3 | `lin_eq`, **`alg_frac`**, `func_concept` |
| 4 | `func_linear`, `deriv_concept` |
| 5 | `deriv_power`, `deriv_sum`, `deriv_product` |
| 6 | **`deriv_quotient`** |

Fixture routes:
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

Base URL in the frontend: `import.meta.env.VITE_API_BASE_URL` (empty = no backend: on-demand translation and intake are turned off gracefully).

| Endpoint | Request | Response |
|---|---|---|
| `GET /health` | | `200 {"status":"ok","version":"<git sha>"}` |
| `POST /translate` | `{"question_id":"ccss_6_ns_a_1__g1","lang":"uk"}` (`question_id` may also be an entry id) | `200 {"question_id","lang","text","key_terms":[{"id","text"}],"translation_status":"machine","cached":true}` |
| `POST /intake` | `{"text","answer"?,"level"?}` | `200 {"status":"ok"\|"not_covered"\|"not_math"\|"too_vague","concept_id","area_id","level","confidence","suspects","alternatives"}` (once, before a diagnosis; the text is never logged; errors `400`, `429`, `503`, and the app then offers the map) |

Errors: `400` bad lang code (must match `^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$`), `404` unknown id, `422` translation failed validation, `429` throttled, `503` Bedrock unavailable. The frontend treats every error the same: fall back to the class language and keep going. Prepared languages are answered from `content.json` without Bedrock. CORS: `http://localhost:5173` plus the deployed web origin (`ALLOWED_ORIGINS`).
