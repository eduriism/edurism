# Demo guide

## Try it

1. Open https://d2h3fdsl95u9lj.cloudfront.net on a phone or laptop **[confirm it's the final build]**. Add `?demo=1` for the fixed seed used in the videos.
2. “Which language do you think in?” — pick yours (any language; the list is searchable). “Which language is your class in?” — pick English (or German).
3. Press Start. On the start screen, type or paste the problem you're stuck on (any language, your answer too if you like) and pick your two languages. Edurism picks where to start, or tells you it couldn't find a topic it covers. You can also pick an example exercise.
4. Answer each question with a number or a fraction (`0.5`, `0,5`, `1/2` all work). Some questions come in your own language.
5. Before the result, say where you think it broke.
6. See the result: the root gap on the map, or “it's the language” with the words to work on. Follow the repair path, then retry the exercise.

## Outcomes to try

| To see | Do this |
|---|---|
| **It's the language** | Class English, your language Spanish. Type the derivative exercise from `../demo-videos.md`; answer the English “Suppose…” questions wrong and everything else right. |
| **It's the maths** | Same languages and exercise. Whenever a sum of fractions appears, add tops and bottoms (1/3 + 1/4 = 2/7), in both languages. |
| **Feel the barrier yourself** | Set the class language to one you can't read (e.g. Turkish) and type a fraction or area word problem. |
| **No topic** | Type an exercise outside the map (e.g. a probability or programming exercise). |

## What is functional, mocked or simulated

| Part | Status |
|---|---|
| Diagnosis engine (Bayesian update, next-question choice, stopping rule) | Functional, in the browser, no AI calls; parity test against the Python reference on 20 fixed cases |
| Reading the typed problem (`POST /intake`) | Functional: one language-model call per session, before the diagnosis, checked in code; never logged |
| Concept map and questions | Functional; [fill the counts and who wrote them after the content freeze] |
| Prepared languages (German, English, Turkish, Spanish) | Functional; machine-translated and checked in code, not yet reviewed by people |
| Other languages, translated on demand | Functional when the API is up; labelled “auto-translated” **[confirm status at the freeze]** |
| Repair paths and retry | Repair path for adding fractions only; other roots go straight to the retry |
| Teacher view | Sample data only, simulated in the browser, labelled as such |
| The students in the pitch videos | Scripted personas with a fixed seed |
| The benchmark students | Simulated |
| Testing | Teammate playtest (`docs/TESTING.md`); no study with real students yet |
