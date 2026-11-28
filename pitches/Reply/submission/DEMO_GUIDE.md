# Demo guide

## Try it

1. Open [app URL] on a phone or laptop.
2. “Which language do you think in?” — pick yours (any language; the list is searchable). “Which language is your class in?” — pick English (or German).
3. Choose a topic: conditional probability, solving linear equations or area of rectangles (or search for one). You see a problem from that topic, taken from an openly licensed source. Search for any other topic and Edurism tells you it doesn't cover it yet.
4. Answer each question with a number or a fraction (`0.5`, `0,5`, `1/2` all work). Some questions come again in your own language.
5. Before the result, say where you think it broke.
6. See the result: the map (✓ answered right, ✗ answered wrong, grey not asked, the next step marked, a language badge where it was the language), and either “it's the language” with the words to work on, or the official standard for the gap concept and one practice question. Then retry the original exercise in the class language.

## Two outcomes to try

| To see | Do this |
|---|---|
| **It's the language** | Class language English, your language Spanish (or one you read well). Answer English questions wrong and the same questions in your language right. |
| **It's the maths** | Same languages. Answer the questions wrong in both languages. |
| **Not covered** | Search for a topic outside the three, e.g. “derivatives”. |
| **Feel the barrier yourself** | Set the class language to one you can't read (e.g. Turkish) and your own language as yours. |

Demo mode with a fixed seed: [`?demo=1`, confirm].

## What is functional, mocked or simulated

| Part | Status |
|---|---|
| Diagnosis engine (Bayesian update, next-question choice, stopping rule) | Functional, in the browser [confirm parity with the Python reference] |
| Concept map and questions ([N] concepts, [N] questions: see `content/sources/README.md`) | Functional. Curated: the map from the Math Coherence Map, every question from a cited, openly licensed source (`content/SOURCES.md`). No AI-written questions. |
| Prepared languages (German, Turkish, Spanish; English is the source) | Functional; machine translations checked in code, not yet reviewed by people |
| Other languages, translated on demand | [Functional / off: confirm]; labelled “auto-translated” |
| Retry of the original exercise | Functional |
| Gap step for a maths root | Functional: the official standard statement and one practice question; no worked examples (planned, from curated material) |
| Teacher view | Sample data only, labelled as such |
| The students in the pitch videos | Scripted personas with a fixed seed |
| The benchmark students | Simulated |
| Testing | Teammate playtest (`docs/TESTING.md`); no study with real students yet |
