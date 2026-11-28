# Benchmark behind slide 6

**Status:** reference run, made with the reference engine (`engine.py`) early in the hackathon. Before the pitch, re-run it with the engine the app ships and put those numbers on slide 6.

`benchmark.py` runs the reference engine (`engine.py`) on simulated learners over the demo concept map (`demo_graph.json`), and compares it with three other strategies. Outputs: `benchmark_results.json` (numbers), `benchmark_output.txt` (console tables) and `benchmark.png` (chart).

## Setup

- 1,000 simulated learners, seed 2026; 30% have a language barrier.
- **Misspecified noise, on purpose:** the engine assumes slip 10%, guess 8% and 30% comprehension under a language barrier. The simulated learners draw slip 5–15%, guess 3–12% and comprehension 15–45%. So the engine isn’t graded on its own model.
- The engine stops at 90% confidence or after 12 questions; non-native learners get the language check first.
- The map: 19 concepts, from arithmetic up to the target `quotient_rule` (university level).

## Main results (what slide 6 says)

| Strategy | Full diagnosis correct | Root concept correct | Questions (mean) | Language-only learners labelled “bad at maths” |
|---|---|---|---|---|
| **Edurism (Bisect)** | **82.2%** | 92.6% | **10.6** | **0%** |
| Ask everything (2 per concept) | 81.6% | 86.6% | 32 | 15.4% |
| Gap finder without a language check | 62.3% | 68.4% | 8.8 | 100% |
| Naive walk-back | 39.2% | 42.1% | 6.7 | 100% |

## Stress test: 25% of learners have a second, unrelated gap

Counted as right if either gap is found.

| Strategy | Full diagnosis correct | Root concept correct | Questions (mean) | Language-only learners labelled “bad at maths” |
|---|---|---|---|---|
| Edurism (Bisect) | 71.2% | 85.1% | 10.8 | 6.2% |
| Ask everything | 77.3% | 83.8% | 32 | 6.2% |
| Gap finder without a language check | 57.5% | 61.9% | 9.3 | 100% |
| Naive walk-back | 45.3% | 48.2% | 6.6 | 100% |

**Limits to admit if the jury asks:**
- With two gaps at once, asking everything is more accurate (77.3% vs 71.2%), with three times the questions.
- These are simulated learners, not real pupils, and the language-only group is small.
- The map goes up to a university target, not The Bridge’s 1F level. For The Bridge, re-run it on a 1F map.

## The app’s engine

The app ships its own engine (TypeScript, with a parity test against the Python reference). Its numbers must match these; if they don’t, the slides change (`../../dev-requirements.md`, item 4).

## Re-run

```
python3 benchmark.py            # defaults: -n 1000 --seed 2026 --target quotient_rule
```

The tables use the standard library only; the chart needs `matplotlib`.
