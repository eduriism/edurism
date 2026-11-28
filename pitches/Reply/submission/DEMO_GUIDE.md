# Demo guide

## Try it

1. Open [app URL] on a phone or laptop.
2. “Which language do you think in?” — pick yours (any language; the list is searchable). “Which language is your class in?” — pick English (or German).
3. Choose the derivative exercise. You see the exercise you “failed”.
4. Answer each question with a number or a fraction (`0.5`, `0,5`, `1/2` all work). Some questions come again in your own language.
5. Before the result, say where you think it broke.
6. See the result: the root gap on the map, or “it's the language” with the words to work on. Follow the repair path, then retry the original exercise.

## Two outcomes to try

| To see | Do this |
|---|---|
| **It's the language** | Class language English, your language Spanish (or one you read well). Answer English questions wrong and the same questions in your language right. |
| **It's the maths** | Same languages. When a sum of fractions appears, add tops and bottoms (1/3 + 1/4 = 2/7), in both languages. |
| **Feel the barrier yourself** | Set the class language to one you can't read (e.g. Turkish) and your own language as yours. |

Demo mode with a fixed seed: [`?demo=1`, confirm].

## What is functional, mocked or simulated

| Part | Status |
|---|---|
| Diagnosis engine (Bayesian update, next-question choice, stopping rule) | Functional, in the browser [confirm parity with the Python reference] |
| Concept map and questions (~[N] concepts, ~[N] questions) | Functional; [hand-written / AI-drafted and reviewed: confirm] |
| Prepared languages ([list]) | Functional, reviewed by team members |
| Other languages, translated on demand | [Functional / off: confirm]; labelled “auto-translated” |
| Repair paths and retry | Functional for [which concepts] |
| Teacher view | Sample data only, labelled as such |
| The students in the pitch videos | Scripted personas with a fixed seed |
| The benchmark students | Simulated |
| Testing | Teammate playtest (`docs/TESTING.md`); no study with real students yet |
