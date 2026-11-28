#!/usr/bin/env python3
"""Benchmark Bisect on simulated learners whose real gaps are known.

Strategies compared on the same population:
  bisect        Bisect: probabilistic search + language branch (this project)
  no_language   the usual "gap finder": same search, but never asks in the learner's language
  ask_all       ask every concept twice (instruction language + learner's language), then decide
  walk_back     no probabilities: walk down the map while answers are wrong

Population (default): every learner failed the target exercise in the instruction language.
30% have a language barrier. Their real gap is uniform over "none" + every prerequisite.
The simulated noise is deliberately different from the engine's assumptions
(slip 5-15%, guess 3-12%, comprehension under a language barrier 15-45%), to test robustness.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
from pathlib import Path

from engine import NONE, Params, PrereqGraph, BisectSession, SimLearner, run

HERE = Path(__file__).resolve().parent


def make_population(g, target, n, rng, p_lang=0.30, p_second_gap=0.0):
    concepts = sorted(g.anc[target] | {target}, key=g.order.get)
    learners = []
    while len(learners) < n:
        root = rng.choice([NONE] + concepts)
        lam = int(rng.random() < p_lang)
        extra = None
        if p_second_gap and root != NONE and rng.random() < p_second_gap:
            unrelated = [c for c in concepts if c != root and c not in g.anc[root] and c not in g.desc[root]]
            extra = rng.choice(unrelated) if unrelated else None
        L = SimLearner(g, root, lam=lam, slip=rng.uniform(0.05, 0.15), guess=rng.uniform(0.03, 0.12),
                       rho=rng.uniform(0.15, 0.45), extra_root=extra)
        if not L.answer(target, "orig", rng):  # only learners who failed the exercise come to Bisect
            learners.append(L)
    return learners


def start_session(g, target, nonnative, params):
    s = BisectSession(g, target, params=params, nonnative=nonnative)
    s.observe(target, "orig", False, s.free_item(target, "orig")["id"], counts=False)
    return s


def strat_bisect(g, target, L, rng, params):
    d = run(start_session(g, target, True, params), lambda v, f, it: L.answer(v, f, rng))
    return d["root"], d["language_barrier"], d["questions"]


def strat_no_language(g, target, L, rng, params):
    d = run(start_session(g, target, False, params), lambda v, f, it: L.answer(v, f, rng))
    return d["root"], False, d["questions"]


def strat_ask_all(g, target, L, rng, params):
    s = start_session(g, target, True, params)
    for v in s.concepts:
        for form in ("orig", "plain"):
            it = s.free_item(v, form)
            s.observe(v, form, L.answer(v, form, rng), it["id"] if it else None)
    d = s.diagnosis()
    return d["root"], d["language_barrier"], d["questions"]


def strat_walk_back(g, target, L, rng, params):
    cur, q = target, 0
    while True:
        failed = []
        for p in sorted(g.parents[cur], key=g.order.get, reverse=True):
            q += 1
            if not L.answer(p, "orig", rng):
                failed.append(p)
        if not failed:
            return cur, False, q
        cur = min(failed, key=g.order.get)


STRATEGIES = {
    "bisect": ("Bisect (this project)", strat_bisect),
    "no_language": ("Gap finder without language check", strat_no_language),
    "ask_all": ("Ask everything (2 per concept)", strat_ask_all),
    "walk_back": ("Naive walk-back", strat_walk_back),
}


def evaluate(g, target, learners, seed, params):
    results = {}
    for key, (label, fn) in STRATEGIES.items():
        rng = random.Random(seed)
        root_ok = lang_ok = full_ok = 0
        qs = []
        lang_only, false_math = 0, 0
        for L in learners:
            root, lang, q = fn(g, target, L, rng, params)
            true_roots = {L.root} | ({L.extra_root} if L.extra_root else set())
            r_ok = root in true_roots
            l_ok = lang == bool(L.lam)
            root_ok += r_ok
            lang_ok += l_ok
            full_ok += r_ok and l_ok
            qs.append(q)
            if L.lam and L.root == NONE:
                lang_only += 1
                false_math += root != NONE
        n = len(learners)
        results[key] = {
            "label": label,
            "full_diagnosis_correct": round(100 * full_ok / n, 1),
            "root_correct": round(100 * root_ok / n, 1),
            "language_correct": round(100 * lang_ok / n, 1),
            "questions_mean": round(statistics.mean(qs), 1),
            "questions_p90": sorted(qs)[int(0.9 * (n - 1))],
            "false_math_diagnosis": round(100 * false_math / lang_only, 1) if lang_only else None,
        }
    return results


def print_table(title, res):
    print(f"\n{title}")
    print(f"{'strategy':<38}{'diagnosis ok':>13}{'root ok':>9}{'language ok':>13}"
          f"{'questions':>11}{'p90':>5}{'false math dx':>15}")
    for r in res.values():
        fm = "-" if r["false_math_diagnosis"] is None else f"{r['false_math_diagnosis']}%"
        print(f"{r['label']:<38}{r['full_diagnosis_correct']:>12}%{r['root_correct']:>8}%"
              f"{r['language_correct']:>12}%{r['questions_mean']:>11}{r['questions_p90']:>5}{fm:>15}")


def chart(res, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    keys = list(res)
    labels = [res[k]["label"].replace(" (", "\n(").replace(" without", "\nwithout") for k in keys]
    acc = [res[k]["full_diagnosis_correct"] for k in keys]
    qs = [res[k]["questions_mean"] for k in keys]
    colors = ["#2a9d8f" if k == "bisect" else "#b8c0c8" for k in keys]

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), dpi=160)
    for ax, vals, title, fmt in ((axes[0], acc, "Correct diagnosis (root + language)", "{:.0f}%"),
                                 (axes[1], qs, "Questions asked (mean)", "{:.1f}")):
        bars = ax.bar(range(len(keys)), vals, color=colors, width=0.62)
        ax.set_xticks(range(len(keys)), labels, fontsize=8.5)
        ax.set_title(title, fontsize=11, loc="left", pad=10)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height(), fmt.format(v),
                    ha="center", va="bottom", fontsize=10, fontweight="bold")
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.tick_params(left=False, labelleft=False)
    axes[0].set_ylim(0, 105)
    axes[1].set_ylim(0, max(qs) * 1.18)
    fig.suptitle("1,000 simulated learners who failed a derivative exercise (30% with a language barrier)",
                 fontsize=10, x=0.01, ha="left", color="#555")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    print(f"\nchart saved to {path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graph", default=str(HERE / "demo_graph.json"))
    ap.add_argument("--target", default="quotient_rule")
    ap.add_argument("-n", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--stop-conf", type=float, default=Params.stop_conf)
    args = ap.parse_args()

    g = PrereqGraph.from_json(args.graph)
    params = Params(stop_conf=args.stop_conf)
    rng = random.Random(args.seed)

    main_pop = make_population(g, args.target, args.n, rng)
    res = evaluate(g, args.target, main_pop, args.seed, params)
    print_table(f"Main benchmark: {args.n} simulated learners, one gap each, noisy answers", res)

    hard_pop = make_population(g, args.target, args.n, rng, p_second_gap=0.25)
    res_hard = evaluate(g, args.target, hard_pop, args.seed, params)
    print_table("Stress test: 25% of learners have a second, unrelated gap (counts as right if either is found)",
                res_hard)

    (HERE / "benchmark_results.json").write_text(json.dumps({"main": res, "stress": res_hard}, indent=2))
    chart(res, HERE / "benchmark.png")


if __name__ == "__main__":
    main()
