#!/usr/bin/env python3
"""Slide 6 benchmark, re-run with the engine the app ships, on the app's real content.

Same design as ../benchmark/benchmark.py (the prototype run behind slide 6 today):
  edurism      the shipped engine (backend/engine/engine.py = the browser engine, by parity test)
  no_language  the same engine, but it never asks in the learner's language
  ask_all      every concept twice (class language + learner's language), then the same Bayes update
  walk_back    no probabilities: walk down the map while answers are wrong

Population: learners who failed the entry exercise in the class language. 30% have a language
barrier; the real gap is uniform over "none" + the entry concept and its prerequisites. The answer
noise is deliberately different from the engine's assumptions (slip 5-15%, guess 3-12%,
comprehension under a language barrier 15-45%). Stress test: 25% also have a second, unrelated gap.

Run from anywhere:  python3 -B benchmark_app.py [--content PATH] [-n 1000] [--seed 2026]
Writes results.json and results.md next to this file. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / "backend"))
from engine.engine import (  # noqa: E402
    Engine, is_mastered, p_correct, prereq_closures, repair_exercise_ids,
)

NONE = "none"


class Learner:
    def __init__(self, closures, root, barrier, slip, guess, rho, extra=None):
        self.root, self.extra, self.barrier = root, extra, barrier
        self.slip, self.guess, self.rho, self.cl = slip, guess, rho, closures

    def knows(self, concept):
        return all(is_mastered(concept, r, self.cl) for r in (self.root, self.extra) if r)

    def answer(self, concept, in_class, rng):
        p = (1 - self.slip) if self.knows(concept) else self.guess
        if in_class and self.barrier:
            p = self.rho * p + (1 - self.rho) * self.guess
        return rng.random() < p


def setup(content, entry_id):
    entry = next(e for e in content["entries"] if e["id"] == entry_id)
    cl = prereq_closures(content)
    concepts = [c["id"] for c in content["concepts"]
                if c["id"] == entry["concept"] or c["id"] in cl[entry["concept"]]]
    return entry, cl, concepts


def population(content, entry_id, n, rng, p_lang=0.30, p_second=0.0, language_only=False):
    entry, cl, concepts = setup(content, entry_id)
    out = []
    while len(out) < n:
        root = NONE if language_only else rng.choice([NONE] + concepts)
        if language_only:
            p_lang = 1.0
        extra = None
        if p_second and root != NONE and rng.random() < p_second:
            unrelated = [c for c in concepts if c != root and c not in cl[root] and root not in cl[c]]
            extra = rng.choice(unrelated) if unrelated else None
        L = Learner(cl, root, rng.random() < p_lang, rng.uniform(0.05, 0.15),
                    rng.uniform(0.03, 0.12), rng.uniform(0.15, 0.45), extra)
        if not L.answer(entry["concept"], True, rng):  # only learners who failed the exercise
            out.append(L)
    return out


def run_engine(content, entry_id, think, cls, L, rng, seed):
    concept_of = {q["id"]: q["concept"] for q in content["questions"]}
    e = Engine(content, entry_id, think, cls, seed)
    while (a := e.next()) is not None:
        e.answer(a, L.answer(concept_of[a.question_id], a.lang == "class", rng))
    r = e.result()
    return (r.root or NONE), r.language_barrier, r.questions_asked


def ask_all(content, entry_id, think, cls, L, rng):
    entry, cl, concepts = setup(content, entry_id)
    rep = repair_exercise_ids(content)
    first = {}
    for q in content["questions"]:
        if q["id"] not in rep:
            first.setdefault(q["concept"], q)
    hyps = [(r, b) for r in concepts + [NONE] for b in (False, True)]
    post = [1 / len(hyps)] * len(hyps)
    asked = 0
    for c in concepts:
        if c not in first:
            continue
        for lang in ("class", "think"):
            ok = L.answer(c, lang == "class", rng)
            asked += 1
            lik = [p_correct(is_mastered(c, r, cl), lang, b) for r, b in hyps]
            w = [p * (x if ok else 1 - x) for p, x in zip(post, lik)]
            s = sum(w)
            post = [x / s for x in w]
    r, b = hyps[max(range(len(hyps)), key=post.__getitem__)]
    return r, b, asked


def walk_back(content, entry_id, L, rng):
    entry, cl, concepts = setup(content, entry_id)
    parents = {c["id"]: c["prereqs"] for c in content["concepts"]}
    order = {c["id"]: i for i, c in enumerate(content["concepts"])}
    cur, q = entry["concept"], 0
    while True:
        failed = []
        for p in sorted(parents[cur], key=order.get, reverse=True):
            q += 1
            if not L.answer(p, True, rng):
                failed.append(p)
        if not failed:
            return cur, False, q
        cur = min(failed, key=order.get)


LABELS = {
    "edurism": "Edurism (the app's engine)",
    "no_language": "Gap finder without language check",
    "ask_all": "Ask everything (2 per concept)",
    "walk_back": "Naive walk-back",
}


def evaluate(content, entry_id, think, cls, learners, seed):
    res = {}
    for key, label in LABELS.items():
        rng = random.Random(seed)
        root_ok = lang_ok = full_ok = lang_only = false_math = 0
        qs = []
        for i, L in enumerate(learners):
            if key == "edurism":
                root, lang, q = run_engine(content, entry_id, think, cls, L, rng, seed + i)
            elif key == "no_language":
                root, lang, q = run_engine(content, entry_id, cls, cls, L, rng, seed + i)
            elif key == "ask_all":
                root, lang, q = ask_all(content, entry_id, think, cls, L, rng)
            else:
                root, lang, q = walk_back(content, entry_id, L, rng)
            r_ok = root in {L.root, L.extra or L.root}
            l_ok = lang == L.barrier
            root_ok += r_ok
            lang_ok += l_ok
            full_ok += r_ok and l_ok
            qs.append(q)
            if L.barrier and L.root == NONE:
                lang_only += 1
                false_math += root != NONE
        n = len(learners)
        res[key] = {
            "label": label,
            "full_diagnosis_correct": round(100 * full_ok / n, 1),
            "root_correct": round(100 * root_ok / n, 1),
            "language_correct": round(100 * lang_ok / n, 1),
            "questions_mean": round(statistics.mean(qs), 1),
            "questions_p90": sorted(qs)[int(0.9 * (n - 1))],
            "language_only_learners": lang_only,
            "false_math_diagnosis": round(100 * false_math / lang_only, 1) if lang_only else None,
        }
    return res


def table(title, res):
    lines = [f"### {title}", "",
             "| Strategy | Full diagnosis correct | Root correct | Language correct | Questions (mean) | p90 | Language-only learners labelled “bad at maths” |",
             "|---|---|---|---|---|---|---|"]
    for r in res.values():
        fm = "–" if r["false_math_diagnosis"] is None else f"{r['false_math_diagnosis']}% (of {r['language_only_learners']})"
        lines.append(f"| {r['label']} | {r['full_diagnosis_correct']}% | {r['root_correct']}% | "
                     f"{r['language_correct']}% | {r['questions_mean']} | {r['questions_p90']} | {fm} |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--content", default=str(REPO / "content" / "content.json"))
    ap.add_argument("--entry", default="entry_derivative")
    ap.add_argument("--think", default="en")
    ap.add_argument("--class-lang", default="de")
    ap.add_argument("-n", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()

    content = json.loads(Path(a.content).read_text(encoding="utf-8"))
    rng = random.Random(a.seed)
    main_pop = population(content, a.entry, a.n, rng)
    res = evaluate(content, a.entry, a.think, a.class_lang, main_pop, a.seed)
    stress_pop = population(content, a.entry, a.n, rng, p_second=0.25)
    res_s = evaluate(content, a.entry, a.think, a.class_lang, stress_pop, a.seed)
    lang_pop = population(content, a.entry, a.n, rng, language_only=True)
    res_l = evaluate(content, a.entry, a.think, a.class_lang, lang_pop, a.seed)

    _, _, concepts = setup(content, a.entry)
    meta = {"content": a.content, "content_version": content.get("version"),
            "concepts_in_map": len(concepts), "questions_in_bank": len(content["questions"]),
            "entry": a.entry, "think_lang": a.think, "class_lang": a.class_lang, "n": a.n, "seed": a.seed}
    (HERE / "results.json").write_text(json.dumps({"meta": meta, "main": res, "stress": res_s, "language_only": res_l}, indent=2))
    md = "\n\n".join([
        "# Slide 6 benchmark with the app's engine",
        "> Simulated learners test the search, not the teaching.",
        f"Content: {meta['questions_in_bank']} questions; map for `{a.entry}`: {meta['concepts_in_map']} concepts. "
        f"{a.n} learners who failed the exercise, 30% with a language barrier, seed {a.seed}, "
        f"think `{a.think}`, class `{a.class_lang}`. Noise deliberately misspecified (slip 5–15%, guess 3–12%, comprehension 15–45%).",
        table("Main: one gap each", res),
        table("Stress test: 25% have a second, unrelated gap (right if either is found)", res_s),
        table(f"Language only: {a.n} learners whose only problem is the language (no maths gap)", res_l),
    ])
    (HERE / "results.md").write_text(md + "\n", encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
