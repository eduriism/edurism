#!/usr/bin/env python3
"""Bisect engine: find where learning broke, and whether it is the concept or the language.

The model
---------
A hypothesis is a pair h = (r, lam):

  r    the most basic concept the learner has NOT mastered among the prerequisites
       of the exercise they failed (or NONE: no concept gap at all). If r is not
       mastered, nothing that depends on r is mastered either; everything else is
       mastered. One "first bad commit", like git bisect.
  lam  1 if the learner has a language barrier with the instruction language.

Answers are noisy (three interpretable parameters):

  P(correct | concept mastered)     = 1 - slip
  P(correct | concept not mastered) = guess
  With lam = 1, a question in the instruction language ("orig") is understood only
  with probability rho; if it is not understood the learner can only guess.
  A question in the learner's own or plain language ("plain") is always understood.

After every answer P(h) is updated with Bayes' rule (multiply by the likelihood,
renormalise). The next question is the (concept, version) pair with the largest
expected information gain, so both "bisecting the map" and "asking the same thing
in your language" fall out of the same rule. The session stops when the most likely
hypothesis reaches stop_conf, or after max_questions.

No language model is called during a session: it runs in milliseconds and offline.
"""
from __future__ import annotations

import argparse
import json
import math
import random
from dataclasses import dataclass
from pathlib import Path

NONE = "NONE"  # hypothesis: no concept gap (the failure was language or a slip)
FORMS = ("orig", "plain")


@dataclass
class Params:
    slip: float = 0.10
    guess: float = 0.08
    rho: float = 0.30
    prior_lang_nonnative: float = 0.40
    prior_lang_native: float = 0.03
    prior_none: float = 1.0        # weight of "no concept gap" (each concept weighs 1.0 by default)
    stop_conf: float = 0.90
    max_questions: int = 12
    language_check_first: bool = True  # non-native learner: first re-ask the failed exercise in their language


def _normalize(xs):
    total = sum(xs)
    return [x / total for x in xs]


def _entropy(ps):
    return -sum(p * math.log2(p) for p in ps if p > 0)


class PrereqGraph:
    """Prerequisite map: an edge u -> v means u is needed to learn v."""

    def __init__(self, nodes: dict, edges: list):
        self.nodes = nodes
        self.parents = {v: set() for v in nodes}
        self.children = {v: set() for v in nodes}
        for u, v in edges:
            if u not in nodes or v not in nodes:
                raise ValueError(f"edge {u} -> {v} uses an unknown concept")
            self.parents[v].add(u)
            self.children[u].add(v)
        self.topo = self._toposort()
        self.order = {v: i for i, v in enumerate(self.topo)}
        self.anc = {v: self._closure(v, self.parents) for v in nodes}
        self.desc = {v: self._closure(v, self.children) for v in nodes}

    def _toposort(self):
        indeg = {v: len(self.parents[v]) for v in self.nodes}
        queue = sorted(v for v, d in indeg.items() if d == 0)
        out = []
        while queue:
            v = queue.pop(0)
            out.append(v)
            for c in sorted(self.children[v]):
                indeg[c] -= 1
                if indeg[c] == 0:
                    queue.append(c)
        if len(out) != len(self.nodes):
            raise ValueError("the prerequisite map has a cycle")
        return out

    @staticmethod
    def _closure(v, nbrs):
        seen, stack = set(), list(nbrs[v])
        while stack:
            u = stack.pop()
            if u not in seen:
                seen.add(u)
                stack.extend(nbrs[u])
        return seen

    def name(self, v):
        return "no concept gap" if v == NONE else self.nodes[v].get("name", v)

    def items(self, v):
        return self.nodes[v].get("items", [])

    @classmethod
    def from_json(cls, path, items_per_node: int = 3):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        nodes = {n["id"]: n for n in data["nodes"]}
        for v, n in nodes.items():
            items = n.setdefault("items", [])
            for k in range(len(items), items_per_node):
                # Placeholder until the real question exists; assumed available in every version.
                items.append({"id": f"{v}#{k + 1}", "text": {}})
        return cls(nodes, [tuple(e) for e in data["edges"]])


class BisectSession:
    def __init__(self, graph: PrereqGraph, target: str, params: Params | None = None,
                 nonnative: bool = True, instruction_lang: str = "de", learner_lang: str = "en",
                 weights: dict | None = None):
        if target not in graph.nodes:
            raise ValueError(f"unknown target concept: {target}")
        self.g, self.t = graph, target
        self.p = params or Params()
        self.nonnative = nonnative
        # A learner who studies in their own language only gets the original version of each question.
        self.forms = FORMS if nonnative else ("orig",)
        self.instruction_lang, self.learner_lang = instruction_lang, learner_lang
        # Candidate roots: the failed concept and everything it depends on, most basic first.
        self.concepts = sorted(graph.anc[target] | {target}, key=graph.order.get)
        self.roots = [NONE] + self.concepts
        self.hyps = [(r, lam) for r in self.roots for lam in (0, 1)]

        self.mastered = []
        for r, _ in self.hyps:
            broken = set() if r == NONE else ({r} | graph.desc[r])
            self.mastered.append({v: v not in broken for v in self.concepts})

        s, gs, rho = self.p.slip, self.p.guess, self.p.rho
        self.pc = {}  # P(correct) for each (concept, version), one entry per hypothesis
        for v in self.concepts:
            for form in FORMS:
                row = []
                for (_, lam), m in zip(self.hyps, self.mastered):
                    know = (1 - s) if m[v] else gs
                    if form == "orig" and lam:
                        know = rho * know + (1 - rho) * gs
                    row.append(know)
                self.pc[(v, form)] = row

        p_lang = self.p.prior_lang_nonnative if nonnative else self.p.prior_lang_native
        weights = weights or {}
        prior = []
        for r, lam in self.hyps:
            w_r = self.p.prior_none if r == NONE else weights.get(r, graph.nodes[r].get("weight", 1.0))
            prior.append(w_r * (p_lang if lam else 1 - p_lang))
        self.post = _normalize(prior)
        self.history = []
        self.used = set()
        self.n_questions = 0

    # ---------- questions ----------
    def _has_form(self, item, form):
        text = item.get("text") or {}
        if not text:
            return True
        return (self.instruction_lang if form == "orig" else self.learner_lang) in text

    def free_item(self, v, form):
        for it in self.g.items(v):
            if it["id"] not in self.used and self._has_form(it, form):
                return it
        return None

    def question_text(self, item, form):
        lang = self.instruction_lang if form == "orig" else self.learner_lang
        return (item.get("text") or {}).get(lang)

    def expected_gain(self, v, form):
        row = self.pc[(v, form)]
        p1 = sum(p * x for p, x in zip(self.post, row))
        if p1 <= 0 or p1 >= 1:
            return 0.0
        post1 = [p * x / p1 for p, x in zip(self.post, row)]
        post0 = [p * (1 - x) / (1 - p1) for p, x in zip(self.post, row)]
        return _entropy(self.post) - p1 * _entropy(post1) - (1 - p1) * _entropy(post0)

    def next_question(self, forms=None):
        """Return (concept, version, item) with the highest expected information gain."""
        forms = forms or self.forms
        if (self.p.language_check_first and self.nonnative and "plain" in forms
                and not any(h["form"] == "plain" for h in self.history)):
            it = self.free_item(self.t, "plain")
            if it is not None:
                return self.t, "plain", it
        best, best_gain = None, -1.0
        for v in self.concepts:
            for form in forms:
                it = self.free_item(v, form)
                if it is None:
                    continue
                gain = self.expected_gain(v, form) + (1e-9 if form == "orig" else 0.0)
                if gain > best_gain:
                    best, best_gain = (v, form, it), gain
        return best

    # ---------- answers ----------
    def observe(self, v, form, correct, item_id=None, counts=True):
        if item_id is None:
            it = self.free_item(v, form)
            item_id = it["id"] if it else f"{v}#extra{len(self.history)}"
        row = self.pc[(v, form)]
        likelihood = row if correct else [1 - x for x in row]
        self.post = _normalize([p * l for p, l in zip(self.post, likelihood)])
        self.used.add(item_id)
        self.history.append({"concept": v, "form": form, "item": item_id, "correct": bool(correct)})
        if counts:
            self.n_questions += 1

    def confidence(self):
        return max(self.post)

    def done(self, forms=None):
        forms = forms or self.forms
        return (self.confidence() >= self.p.stop_conf
                or self.n_questions >= self.p.max_questions
                or self.next_question(forms) is None)

    # ---------- result ----------
    def root_marginals(self):
        out = {r: 0.0 for r in self.roots}
        for (r, _), p in zip(self.hyps, self.post):
            out[r] += p
        return out

    def p_language(self):
        return sum(p for (_, lam), p in zip(self.hyps, self.post) if lam)

    def mastery(self):
        return {v: sum(p for p, m in zip(self.post, self.mastered) if m[v]) for v in self.concepts}

    def repair_path(self, root):
        """Shortest chain of concepts from the root up to the failed exercise."""
        prev, frontier = {root: None}, [root]
        while frontier:
            nxt = []
            for u in frontier:
                for c in sorted(self.g.children[u], key=self.g.order.get):
                    if c not in prev and (c == self.t or c in self.g.anc[self.t]):
                        prev[c] = u
                        nxt.append(c)
            frontier = nxt
        if self.t not in prev:
            return [root]
        path, v = [], self.t
        while v is not None:
            path.append(v)
            v = prev[v]
        return path[::-1]

    def diagnosis(self):
        roots = self.root_marginals()
        root = max(roots, key=roots.get)
        p_lang = self.p_language()
        failed_orig = {h["item"] for h in self.history
                       if h["form"] == "orig" and not h["correct"]
                       and any(x["concept"] == h["concept"] and x["form"] == "plain" and x["correct"]
                               for x in self.history)}
        terms = sorted({t for v in self.concepts for it in self.g.items(v)
                        if it["id"] in failed_orig for t in it.get("key_terms", [])})
        path = [] if root == NONE else self.repair_path(root)
        top = sorted(roots.items(), key=lambda kv: -kv[1])[:4]
        return {
            "root": root,
            "root_name": self.g.name(root),
            "p_root": round(roots[root], 3),
            "language_barrier": p_lang >= 0.5,
            "p_language": round(p_lang, 3),
            "confidence": round(self.confidence(), 3),
            "questions": self.n_questions,
            "repair_path": path,
            "blocking_terms": terms,
            "mastery": {v: round(p, 3) for v, p in self.mastery().items()},
            "top_roots": [(r, round(p, 3)) for r, p in top],
            "history": self.history,
        }


def run(session: BisectSession, answer_fn, forms=None, on_step=None):
    """Ask questions until the session is done. answer_fn(concept, version, item) -> bool."""
    forms = forms or session.forms
    while not session.done(forms):
        v, form, it = session.next_question(forms)
        correct = answer_fn(v, form, it)
        session.observe(v, form, correct, it["id"])
        if on_step:
            on_step(session, v, form, correct)
    return session.diagnosis()


class SimLearner:
    """Simulated learner with known gaps, used by the CLI demo and the benchmark."""

    def __init__(self, graph, root, lam=0, slip=0.10, guess=0.08, rho=0.30, extra_root=None):
        self.broken = set()
        for r in (root, extra_root):
            if r and r != NONE:
                self.broken |= {r} | graph.desc[r]
        self.root, self.extra_root, self.lam = root, extra_root, lam
        self.slip, self.guess, self.rho = slip, guess, rho

    def answer(self, v, form, rng):
        know = (1 - self.slip) if v not in self.broken else self.guess
        if form == "orig" and self.lam:
            know = self.rho * know + (1 - self.rho) * self.guess
        return rng.random() < know


# ---------------------------------------------------------------- CLI
def _print_step(session, v, form, correct):
    roots = session.root_marginals()
    top = sorted(roots.items(), key=lambda kv: -kv[1])[:3]
    tops = ", ".join(f"{session.g.name(r)} {p:.0%}" for r, p in top)
    mark = "right" if correct else "wrong"
    version = "instruction language" if form == "orig" else "learner's language"
    print(f"Q{session.n_questions:>2}  {session.g.name(v):<42} [{version}]  {mark:<5}"
          f"  -> P(language barrier) {session.p_language():.0%} | {tops}")


def _print_diagnosis(d):
    print("\nDiagnosis")
    print(f"  root:              {d['root_name']}  (P = {d['p_root']:.0%})")
    print(f"  language barrier:  {'yes' if d['language_barrier'] else 'no'}  (P = {d['p_language']:.0%})")
    if d["blocking_terms"]:
        print(f"  blocking words:    {', '.join(d['blocking_terms'])}")
    print(f"  questions asked:   {d['questions']}")
    if d["repair_path"]:
        print("  repair path:       " + " -> ".join(d["repair_path"]))


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="Bisect: find where learning broke.")
    ap.add_argument("--graph", default=str(here / "demo_graph.json"))
    ap.add_argument("--target", default="quotient_rule", help="the concept of the exercise the learner failed")
    ap.add_argument("--native", action="store_true", help="the learner studies in their own language")
    ap.add_argument("--instruction-lang", default="de")
    ap.add_argument("--learner-lang", default="en")
    ap.add_argument("--simulate", metavar="ROOT",
                    help="watch a simulated learner whose gap is ROOT (a concept id, or NONE)")
    ap.add_argument("--language-barrier", action="store_true", help="the simulated learner has a language barrier")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    g = PrereqGraph.from_json(args.graph)
    s = BisectSession(g, args.target, nonnative=not args.native,
                      instruction_lang=args.instruction_lang, learner_lang=args.learner_lang)
    first = s.free_item(args.target, "orig")
    s.observe(args.target, "orig", False, first["id"], counts=False)  # the learner arrives after failing this
    print(f"Failed exercise: {g.name(args.target)}\n")

    if args.simulate:
        if args.simulate != NONE and args.simulate not in g.nodes:
            raise SystemExit(f"unknown concept: {args.simulate}")
        learner = SimLearner(g, args.simulate, lam=int(args.language_barrier))
        rng = random.Random(args.seed)

        def answer(v, form, it):
            return learner.answer(v, form, rng)
    else:
        def answer(v, form, it):
            text = s.question_text(it, form)
            version = "instruction language" if form == "orig" else "learner's language"
            print(f"\n[{g.name(v)} | {version}]")
            print(text or f"(question {it['id']} not written yet: answer as the learner would)")
            while True:
                a = input("Right or wrong? [r/w] ").strip().lower()
                if a in ("r", "w"):
                    return a == "r"

    d = run(s, answer, on_step=_print_step)
    _print_diagnosis(d)


if __name__ == "__main__":
    main()
