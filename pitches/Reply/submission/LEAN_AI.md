# Lean AI (Level 3)

## The focused task

Diagnose, for one failed maths exercise, where the student's knowledge broke and whether language is in the way, in about ten questions.

## Which parts need AI, and which don't

| Task | Done by | Why |
|---|---|---|
| Draft the map of concepts | A language model; a person reviews it | Slow by hand; a wrong map means a wrong diagnosis |
| Write the questions | A language model, as structured output; code checks every answer | Many short questions; answers must be exact |
| Translate a question | A language model, once per question and language; checked, then cached | Any language, paid for once |
| Choose the next question | The probability engine, no language model | Exact, explainable, instant, offline |
| Check an answer | Code: exact number match | No model needed |

[Confirm with the devs which rows a model really did in this build.]

## Comparison with a baseline

Baseline: a language model doing the whole diagnosis on the same question bank (`backend/benchmark/llm_baseline.py`): each turn it returns the next question or a final diagnosis, at most 12 turns.

| Measure | Edurism engine | Language-model diagnoser |
|---|---|---|
| Full diagnosis correct | [x]% | [x]% |
| Root concept correct | [x]% | [x]% |
| Language part correct | [x]% | [x]% |
| Questions asked (mean) | [x] | [x] |
| Model calls per diagnosis | 0 | [x] |
| Tokens per diagnosis (in / out) | 0 | [x] / [x] |
| Time per question (p50 / p95) | [x] ms (browser) | [x] / [x] s |
| Estimated cost per diagnosis | €0 at run time | €[x] |

**Test conditions:** [N] simulated students, seeds [..], the same answer-noise ranges as the main benchmark; model [id] on [Bedrock / OpenRouter]; prices checked on [date]. The baseline prompt was not tuned to lose.

One-off content cost, for completeness: [tokens and € to generate and translate the question bank, per language].

## Sustainability

- Lower cost alone is not proof of lower environmental impact. We have no energy measurements; we report model calls and tokens as proxies, and say so.
- At run time Edurism makes no model calls: the work is a few thousand arithmetic operations in the student's browser. Translations are made once per question and language and reused by every student.
- [If the provider publishes energy or emissions figures for the model, add them here as an estimate, with the source.]

## Trade-offs

- **Quality:** the engine is only as good as the map and the answer model; a language model is more flexible with unexpected answers. We keep the language model where flexibility matters (writing, translating) and the engine where exactness matters (choosing, deciding).
- **Explainability:** every diagnosis can be traced to the answers and the probabilities; the same answers always give the same diagnosis.
- **Privacy and reliability:** no student answer leaves the browser; the diagnosis works offline and if the backend is down.
- **Cost:** grows with the question bank, not with the number of students.
