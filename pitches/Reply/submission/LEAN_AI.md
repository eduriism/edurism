# Lean AI (Level 3)

## The focused task

Diagnose, for one failed maths exercise, where the student's knowledge broke and whether language is in the way, in about ten questions.

## Which parts need AI, and which don't

| Task | Done by | Why |
|---|---|---|
| Draft the map of concepts | Our team, by hand, in this build (for a new course, a language model would draft it and a person would review it) | A wrong map means a wrong diagnosis |
| Write the questions | Our team, with AI assistance for drafting, and openly licensed sources for new topics; code checks every answer with sympy [confirm after the content freeze] | The answer must be exact |
| Translate a question | A language model, once per question and language; checked in code, then cached | Any language, paid for once |
| Read the problem the student types (`POST /intake`) | A language model, **once per session**, as structured output; code checks it picks an exercise we have, or says it found no topic | Any wording, any language; honest when a topic isn't covered |
| Choose the next question | The probability engine, no language model | Exact, explainable, instant, in the browser |
| Check an answer | Code: exact fraction match | No model needed |

## Comparison with a baseline

Baseline: a language model doing the whole diagnosis on the same question bank (`backend/benchmark/llm_baseline.py`, prompt `a7-v1`). Each turn it returns the next question or a final diagnosis, at most 12 turns. Full results: `backend/benchmark/results/comparison.md`.

| Measure | Edurism engine | Language-model diagnoser |
|---|---|---|
| Full diagnosis correct | 75.0% [53.1%, 88.8%] | 40.0% [21.9%, 61.3%] |
| Root concept correct | 95.0% [76.4%, 99.1%] | 70.0% [48.1%, 85.5%] |
| Language part correct | 80.0% [58.4%, 91.9%] | 70.0% [48.1%, 85.5%] |
| Questions asked (mean) | 9.95 | 9.0 |
| Model calls per diagnosis | 0 | 10.8 (max 15) |
| Tokens per diagnosis | 0 | 4,010 input / 1,510 output, plus 34,814 cache read and 310 cache write |
| Time | 11.89 ms compute per diagnosis (Python, a laptop) | 855 ms / 1,122 ms per call (p50 / p95); 13.7 s / 16.7 s per diagnosis |
| Invalid moves | 0 (cannot happen) | 16, affecting 8 of 20 students |
| Cost per diagnosis | USD 0 at run time | USD 0.001697 |

95% Wilson intervals in brackets. On 500 simulated students the engine gets 94.6% root, 85.4% language and 81.8% both right, in 9.5 questions on average (`backend/benchmark/results/engine.json`).

**Test conditions:** 20 simulated students (seed 1), the same draws for both columns; they answer with the engine's own noise model (slip 10%, guess 8%, 30% right in the class language with a barrier), which is the engine's home ground. Model `eu.anthropic.claude-haiku-5-5` on Amazon Bedrock (EU inference profile, eu-west-1), maxTokens 300, prompt caching on, no extended thinking. Prices (USD per 1M tokens, checked 28 Nov 2026): input 0.11, output 0.55, cache read 0.011, cache write 0.1375. The baseline prompt was not tuned to lose.

**The one call per session:** `/intake` reads the typed problem once, before the diagnosis. [Fill in its measured tokens and latency from the Lambda logs.]

## Sustainability

- Lower cost alone is not proof of lower environmental impact. We have no energy measurements; we report model calls and tokens as proxies, and say so.
- During the diagnosis Edurism makes no model calls: the work is a few thousand arithmetic operations in the student's browser. Per session there is one call to read the typed problem, against about 11 calls for a language-model diagnoser. Translations are made once per question and language and reused by every student.

## Trade-offs

- **Quality:** the engine is only as good as the map and the answer model; a language model is more flexible with unexpected wording. So the language model does the flexible parts (reading the typed problem, translating) and the engine the exact ones (choosing, deciding).
- **Coverage:** students can type anything, but Edurism only diagnoses topics on the map, with questions from the checked bank. Outside it, it says it found no topic instead of improvising questions.
- **Explainability:** every diagnosis can be traced to the answers and the probabilities; the same answers always give the same diagnosis.
- **Privacy and reliability:** no student answer leaves the browser; the typed problem is read once and never logged. If the backend is down, the built-in examples still work.
- **Cost:** grows with the question bank, not with the number of students.
