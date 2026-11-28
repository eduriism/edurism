# Slide 6 benchmark, with the engine the app ships

**Status:** ready, run on 28 Nov on the current `content/content.json` (68 questions). **Not on the slides yet**: the team decided to update slide 6 (IMC and Reply) and backup B4 (Reply) once the question bank is final. Re-run then:

```
python3 -B pitches/IMC/evidence/benchmark_app/benchmark_app.py     # about 20 s, standard library only
```

It writes `results.json` and `results.md` here.

## What is different from `../benchmark/`

`../benchmark/` (the numbers on slide 6 today) used a prototype engine and its own 19-concept map. This one uses `backend/engine/engine.py`, which the parity test keeps identical to the engine in the browser, and the app's own content (entry: Leo's derivative, 16 concepts in its map, class language German, thinking in English). The design is the same: four strategies, 1,000 learners who failed the exercise, 30% with a language barrier, answer noise deliberately misspecified, a stress test with a second gap. New: a separate population of 1,000 language-only learners, because in the main population that group has only 13 learners, too few to quote.

## Results on 28 Nov (current content)

| Strategy | Full diagnosis correct | Questions (mean) | Language-only learners labelled “bad at maths” (n = 1,000) |
|---|---|---|---|
| **Edurism (the app’s engine)** | **85.9%** | **10.1** | **10.1%** |
| Ask everything (2 per concept) | 80.8% | 32 | 24.5% |
| Gap finder without a language check | 60.5% | 8.1 | 98.4% |
| Naive walk-back | 44.4% | 8.0 | 100% |

Stress test (25% with a second gap): Edurism 75.2% in 10.5 questions, ask everything 78.1% in 32.

## What changes on the slides when we update

- The headline holds and gets slightly better: more accurate than asking all 32 questions, with a third of them.
- **The “Edurism: 0%” claim does not hold with the app’s engine.** It labels about 1 in 10 language-only learners “bad at maths”; a fixed test about 1 in 4; a gap finder without the language check almost all of them. Proposed lines:
  - IMC: “A gap-finder that ignores language labelled almost every pupil whose only problem was language as bad at maths. Edurism: one in ten.”
  - Reply: “A fixed test that asks all 32 questions still calls one in four language-only students bad at maths. Edurism: one in ten — with a third of the questions.”
- Limits to admit: simulated learners; one entry exercise (the derivative); with two gaps at once asking everything is slightly more accurate (78.1% vs 75.2%) with three times the questions.
