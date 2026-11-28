# Slide 6 benchmark with the app's engine

> Simulated learners test the search, not the teaching.

Content: 68 questions; map for `entry_derivative`: 16 concepts. 1000 learners who failed the exercise, 30% with a language barrier, seed 2026, think `en`, class `de`. Noise deliberately misspecified (slip 5–15%, guess 3–12%, comprehension 15–45%).

### Main: one gap each

| Strategy | Full diagnosis correct | Root correct | Language correct | Questions (mean) | p90 | Language-only learners labelled “bad at maths” |
|---|---|---|---|---|---|---|
| Edurism (the app's engine) | 85.9% | 93.1% | 90.3% | 10.1 | 12 | 15.4% (of 13) |
| Gap finder without language check | 60.5% | 65.8% | 65.4% | 8.1 | 12 | 100.0% (of 13) |
| Ask everything (2 per concept) | 80.8% | 83.8% | 96.8% | 32 | 32 | 46.2% (of 13) |
| Naive walk-back | 44.4% | 48.9% | 65.4% | 8.0 | 10 | 100.0% (of 13) |

### Stress test: 25% have a second, unrelated gap (right if either is found)

| Strategy | Full diagnosis correct | Root correct | Language correct | Questions (mean) | p90 | Language-only learners labelled “bad at maths” |
|---|---|---|---|---|---|---|
| Edurism (the app's engine) | 75.2% | 90.7% | 81.8% | 10.5 | 12 | 12.5% (of 16) |
| Gap finder without language check | 61.6% | 67.2% | 68.6% | 8.3 | 12 | 100.0% (of 16) |
| Ask everything (2 per concept) | 78.1% | 84.2% | 92.5% | 32 | 32 | 18.8% (of 16) |
| Naive walk-back | 48.5% | 53.0% | 68.6% | 8.2 | 10 | 100.0% (of 16) |

### Language only: 1000 learners whose only problem is the language (no maths gap)

| Strategy | Full diagnosis correct | Root correct | Language correct | Questions (mean) | p90 | Language-only learners labelled “bad at maths” |
|---|---|---|---|---|---|---|
| Edurism (the app's engine) | 81.8% | 89.9% | 89.6% | 9.4 | 12 | 10.1% (of 1000) |
| Gap finder without language check | 0.0% | 1.6% | 0.0% | 8.5 | 12 | 98.4% (of 1000) |
| Ask everything (2 per concept) | 74.6% | 75.5% | 98.5% | 32 | 32 | 24.5% (of 1000) |
| Naive walk-back | 0.0% | 0.0% | 0.0% | 8.6 | 10 | 100.0% (of 1000) |
