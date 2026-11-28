# Lean AI (Level 3)

## The focused task

Diagnose, for one failed maths exercise, where the student's knowledge broke and whether language is in the way, in at most 12 questions.

## Which parts need AI, and which don't

| Task | Done by | Why |
|---|---|---|
| The map of concepts | An expert graph (the Math Coherence Map), no language model | A wrong map means a wrong diagnosis |
| The questions | Openly licensed sources, cited per item; no language model | Answers must be exact and trustworthy |
| Translate a question | A language model, once per question and language; checked, then cached | Any language, paid for once |
| Choose the next question | The probability engine, no language model | Exact, explainable, instant, offline |
| Check an answer | Code: exact number match | No model needed |

In v2 a model does one row only: translation.

## Comparison with a baseline

Baseline: a language model doing the whole diagnosis on the same question bank (`backend/benchmark/llm_baseline.py`): each turn it returns the next question or a final diagnosis, at most 12 turns.

| Measure | Edurism engine | Language-model diagnoser |
|---|---|---|
| Full diagnosis correct | 90.0% | 35.0% |
| Root concept correct | 95.0% | 55.0% |
| Language part correct | 95.0% | 70.0% |
| Questions asked (mean) | 8.85 | 9.75 |
| Model calls per diagnosis | 0 | 12.35 |
| Tokens per diagnosis (in / out) | 0 | 5,856 / 1,907 (plus 49,816 cache-read) |
| Time per model call (p50 / p95) | no model call (about 35 ms compute per diagnosis, Python) | 0.86 / 1.27 s |
| Estimated cost per diagnosis | USD 0 at run time | USD 0.0023 |

**Test conditions:** 20 simulated students (seed 1), answering with the engine's own noise model (slip 0.10, guess 0.08); model `eu.anthropic.claude-haiku-5-5` on Amazon Bedrock; prices checked on 28 Nov 2026. The baseline prompt was not tuned to lose. **Measured on the v2 content pack** (24 concepts, 68 sourced questions, 3 entries); n = 20, so the intervals are wide (full diagnosis: engine 69.9-97.2%, model 18.1-56.7%). On 500 simulated students (v2 content) the engine gets the full diagnosis right 85.4% of the time with 9.2 questions on average. Full results and method: `backend/benchmark/results/comparison.md`.

One-off content cost, for completeness: [tokens and € to translate the question bank, per language].

## Sustainability

- Lower cost alone is not proof of lower environmental impact. We have no energy measurements; we report model calls and tokens as proxies, and say so.
- At run time Edurism makes no model calls: the work is a few thousand arithmetic operations in the student's browser. Translations are made once per question and language and reused by every student.
- [If the provider publishes energy or emissions figures for the model, add them here as an estimate, with the source.]

## Trade-offs

- **Quality:** the engine is only as good as the map and the answer model; a language model is more flexible with unexpected answers. We keep the language model where flexibility matters (translating) and the engine where exactness matters (choosing, deciding); the maths itself comes from curated, licensed sources.
- **Explainability:** every diagnosis can be traced to the answers and the probabilities; the same answers always give the same diagnosis.
- **Privacy and reliability:** no student answer leaves the browser; the diagnosis works offline and if the backend is down.
- **Cost:** grows with the question bank, not with the number of students.
