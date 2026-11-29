"""Prune the graph and the bank: merge near-duplicate concepts, drop malformed questions.

    python -m pipeline.v3.prune            # rewrite content/bank/ and content/graph.json
    python -m pipeline.v3.prune --check    # report only, write nothing

Deterministic, no AI, idempotent (a second run changes nothing):

1. **Merges** (``MERGES``, drop -> keep, chosen by hand): near-duplicate concepts, such as
   "rectangle area by tiling" next to "rectangle area by multiplying", become one. The kept
   concept keeps its id, name and official statement. ``apply_merges`` is what
   ``pipeline.v3.sources.all_concepts`` uses, so every later build, generation or translation
   run sees the merged graph: prerequisite edges through a dropped concept are rewired to the
   kept one, the kept one inherits the dropped one's prerequisites, and no edge that would make
   a cycle is added.
2. **Questions of a dropped concept** move to the kept concept (``concept`` is updated, the id
   stays), then are checked like every other question.
3. **Malformed questions are removed:** everything ``lint.lint_question`` rejects at the kept
   concept's level, plus ``quality_issues`` (multi-part, explain/yes-no tasks, blanks and boxes
   that aren't there, template artifacts such as ``+ -1x`` or ``(x - 0)``). ``{{2}}`` in maths
   is normalised to ``{2}`` (same rendering, cleaner text) in every language.
4. **At most ``MAX_PER_CONCEPT`` questions per concept**, chosen human-reviewed first, then
   imported, then one per template (texts that differ only in their numbers) round-robin, then
   bank order. A session uses at most ``engine.session.PER_CONCEPT`` per concept anyway.
5. The graph is rebuilt (``pipeline.v3.build``), which validates everything again.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from typing import Any

from pipeline.v3.common import (
    BANK_DIR,
    GRAPH_PATH,
    MIN_QUESTIONS,
    TRANSLATIONS,
    read_json,
    write_json,
)
from pipeline.v3.lint import lint_question

#: Most questions a concept keeps (engine.session.PER_CONCEPT = 6 are used per session).
MAX_PER_CONCEPT = 6

#: Near-duplicate concepts: dropped id -> kept id. The kept concept is the broader one, or the
#: one other parts of the app already refer to (e.g. ccss_8_ee_c_7_b, ccss_7_ee_b_4_a).
MERGES: dict[str, str] = {
    # School (K-8)
    "ccss_3_md_c_7_a": "ccss_3_md_c_7_b",  # rectangle area by tiling -> by multiplying
    "ccss_3_md_c_5": "ccss_3_md_c_6",  # area as an attribute -> area by counting unit squares
    "ccss_5_md_c_3": "ccss_5_md_c_4",  # volume as an attribute -> volume by counting cubes
    "ccss_5_md_c_5_a": "ccss_5_md_c_4",  # volume by packing cubes -> volume by counting cubes
    "ccss_4_nf_b_4_b": "ccss_4_nf_b_4",  # multiply unit-fraction multiples -> fraction x whole
    "ccss_4_nf_b_4_c": "ccss_4_nf_b_4",  # word problems, fraction x whole -> fraction x whole
    "ccss_4_nf_b_3_d": "ccss_4_nf_b_3_a",  # fraction +/- word problems -> fraction +/-
    "ccss_6_rp_a_3_a": "ccss_6_rp_a_3",  # tables of equivalent ratios -> ratio reasoning
    "ccss_6_rp_a_3_b": "ccss_6_rp_a_2",  # unit rate and unit price -> unit rates
    "ccss_7_ee_b_4": "ccss_7_ee_b_4_a",  # equations from quantities -> two-step equations
    "ccss_7_ns_a_2_a": "ccss_7_ns_a_2",  # multiply signed numbers -> multiply/divide rationals
    "ccss_7_ns_a_2_c": "ccss_7_ns_a_2",  # multiply/divide rationals (properties) -> same
    "ccss_8_ee_c_7": "ccss_8_ee_c_7_b",  # linear equations in one variable -> with brackets
    "ccss_7_ns_a_1_a": "ccss_7_ns_a_1_b",  # quantities that combine to zero -> add rationals
    "ccss_7_ns_a_1_d": "ccss_7_ns_a_1_b",  # add/subtract rationals flexibly -> add rationals
    "ccss_6_ns_c_6_a": "ccss_6_ns_c_6_c",  # opposites on the number line -> rationals on it
    "ccss_6_ns_c_7_a": "ccss_6_ns_c_7_b",  # inequalities as positions -> order of rationals
    "ccss_6_ns_c_7_d": "ccss_6_ns_c_7_c",  # absolute value vs order -> absolute value
    "ccss_2_oa_b_2": "ccss_1_oa_c_6",  # +/- within 20 mentally -> +/- within 20 fluently
    "ccss_3_nbt_a_2": "ccss_2_nbt_b_7",  # +/- within 1000 fluently -> +/- within 1000
    "ccss_5_nbt_b_5": "ccss_4_nbt_b_5",  # multiply multi-digit fluently -> multi-digit
    "ccss_5_nbt_a_1": "ccss_4_nbt_a_1",  # digit values, all places -> digit values
    "ccss_5_nf_a_2": "ccss_5_nf_a_1",  # fraction +/- problems -> unlike fractions +/-
    "ccss_5_nf_b_6": "ccss_5_nf_b_4",  # real-world fraction x -> multiply fractions
    "ccss_5_g_a_2": "ccss_5_g_a_1",  # points in the first quadrant -> coordinate axes
    "ccss_6_ee_a_4": "ccss_6_ee_a_3",  # equivalent expressions -> rewrite with properties
    "ccss_7_ee_a_2": "ccss_7_ee_a_1",  # rewrite to show relationships -> linear expressions
    "ccss_6_ee_b_5": "ccss_6_ee_b_7",  # test values in equations -> solve equations
    "ccss_7_ns_a_3": "ccss_7_ee_b_3",  # problems with four operations -> multi-step problems
    "ccss_8_g_b_6": "ccss_8_g_b_7",  # explain Pythagoras -> use Pythagoras
    "ccss_k_cc_b_4_a": "ccss_k_cc_b_5",  # one number name per object -> count objects
    "ccss_k_cc_b_4_b": "ccss_k_cc_b_5",  # last number gives the total -> count objects
    "ccss_k_oa_a_4": "ccss_k_oa_a_3",  # partner that makes ten -> pairs that make a number
    "ccss_4_oa_a_1": "ccss_4_oa_a_2",  # read multiplicative comparisons -> solve them
    "ccss_3_oa_b_6": "ccss_3_oa_a_4",  # divide via missing factor -> unknowns in x and /
    "ccss_1_oa_b_4": "ccss_1_oa_d_8",  # unknown addend -> unknown in three-number equations
    "ccss_5_oa_a_2": "ccss_5_oa_a_1",  # write numerical expressions -> evaluate them
    # High school
    "ccss_hss_id_c_7": "ccss_8_sp_a_3",  # slope and intercept of linear models (same name)
    "ccss_hss_id_b_6_c": "ccss_8_sp_a_2",  # fit a line to a scatter plot (same skill)
    "ccss_hss_id_b_5": "ccss_8_sp_a_4",  # two-way frequency tables (same skill)
    "ccss_hss_cp_b_6": "ccss_hss_cp_a_3",  # conditional probability from outcomes -> same
    "ccss_hsf_if_c_8_a": "ccss_hsa_sse_b_3_b",  # factor / complete the square in quadratics
    "ccss_hsa_rei_b_4_a": "ccss_hsa_rei_b_4_b",  # derive quadratic formula -> solve quadratics
    "ccss_hsf_if_c_8_b": "ccss_hsf_le_b_5",  # exponential growth/decay -> its parameters
    "ccss_hsf_if_a_1": "ccss_8_f_a_1",  # functions as domain-to-range -> input-output rules
    "ccss_hsf_if_c_9": "ccss_8_f_a_2",  # compare functions represented differently (same)
    "ccss_hsn_rn_a_1": "ccss_hsn_rn_a_2",  # meaning of rational exponents -> rewrite radicals
    "ccss_hsg_srt_d_10": "ccss_hsg_srt_d_11",  # prove Laws of Sines/Cosines -> apply them
    "ccss_hsa_apr_d_7": "ccss_hsa_apr_d_6",  # operate with rational expressions -> rewrite
    "ccss_hsa_ced_a_3": "ccss_hsa_ced_a_2",  # constraints as systems -> equations in 2 variables
    "ccss_hsa_sse_a_1": "ccss_hsa_sse_a_2",  # parts of expressions -> rewrite expressions
    "ccss_hss_id_b_6_b": "ccss_hss_id_b_6_a",  # residuals -> fit a function to data
    "ccss_hss_id_a_3": "ccss_hss_id_a_2",  # shape and spread -> centre and spread
    "ccss_hss_id_a_1": "ccss_6_sp_b_4",  # plot data on a number line (same skill)
    "ccss_hsg_srt_b_4": "ccss_hsg_co_c_10",  # "Prove theorems about triangles" (same name)
    "ccss_hsg_co_b_7": "ccss_hsg_co_b_6",  # triangle congruence -> congruence by rigid motions
    "ccss_hsg_co_b_8": "ccss_hsg_co_b_6",  # congruence criteria -> congruence by rigid motions
    "ccss_hsg_co_d_13": "ccss_hsg_co_d_12",  # constructions in circles -> constructions
    "ccss_hsg_co_a_5": "ccss_hsg_co_a_4",  # draw transformations -> define transformations
    # University
    "uni_calculus_1__function_limit_intuition": "uni_calculus_1__limit_laws_algebra",
    "uni_calculus_2__riemann_sums": "uni_calculus_2__definite_integral_as_limit",
    "uni_calculus_2__taylor_polynomials": "uni_calculus_2__taylor_series_convergence",
    "uni_linear_algebra__orthogonal_diagonalisation": "uni_linear_algebra__diagonalisation",
    "uni_discrete_math__propositions_and_connectives": "uni_discrete_math__truth_tables",
    "uni_discrete_math__logical_equivalence": "uni_discrete_math__truth_tables",
    "uni_discrete_math__set_proofs_and_venn": "uni_discrete_math__sets_and_set_operations",
}


def resolve(cid: str) -> str:
    """Where a (possibly merged) concept id lives now."""
    seen: set[str] = set()
    while cid in MERGES and cid not in seen:
        seen.add(cid)
        cid = MERGES[cid]
    return cid


def _reaches(prereqs: dict[str, list[str]], start: str, target: str) -> bool:
    """True if `target` is `start` or one of its transitive prerequisites."""
    stack, seen = [start], set()
    while stack:
        x = stack.pop()
        if x == target:
            return True
        if x in seen:
            continue
        seen.add(x)
        stack.extend(prereqs.get(x, []))
    return False


def apply_merges(concepts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The concept list without merged concepts, edges rewired, still acyclic. Pure."""
    ids = {c["id"] for c in concepts}
    by_id = {c["id"]: c for c in concepts}
    kept = [c for c in concepts if resolve(c["id"]) == c["id"]]
    absorbed: dict[str, list[str]] = defaultdict(list)
    for drop in MERGES:
        if drop in ids and resolve(drop) in ids:
            absorbed[resolve(drop)].append(drop)

    prereqs: dict[str, list[str]] = {c["id"]: [] for c in kept}

    def add(cid: str, p: str) -> None:
        p = resolve(p)
        if p == cid or p not in prereqs or p in prereqs[cid]:
            return
        if _reaches(prereqs, p, cid):  # the edge would close a cycle
            return
        prereqs[cid].append(p)

    # Own (rewired) edges first, in listed order, then the absorbed concepts' edges.
    for c in kept:
        for p in c["prereqs"]:
            add(c["id"], p)
    for c in kept:
        for drop in sorted(absorbed.get(c["id"], [])):
            for p in by_id[drop]["prereqs"]:
                add(c["id"], p)
    return [{**c, "prereqs": prereqs[c["id"]]} for c in kept]


# --- question quality ------------------------------------------------------------------------

_MATH = re.compile(r"\$[^$]*\$")
_DOUBLE_BRACE = re.compile(r"\{\{([^{}]*)\}\}")
QUALITY_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "asks for an explanation",
        re.compile(r"\b(explain|describe|justify|prove|show that)\b", re.I),
    ),
    (
        "answer coded as a number (1 for yes ...)",
        re.compile(r"\banswer (with )?(the number )?-?\d+ for\b|\b1 for yes\b|true or false", re.I),
    ),
    ("a box or blank that isn't there", re.compile(r"goes in the box|box number|\bblank\b", re.I)),
    ("asks about a method, not a number", re.compile(r"\bwhich (order|way|method|step)\b", re.I)),
    (
        "two questions in one (which ...? give the number of ...)",
        re.compile(r"\bwhich\b[^.?]*\?\s*(give|answer with) the number of", re.I),
    ),
    ("more than one question", re.compile(r"\?[^?]*\?[^?]*\?")),
    ("template artifact (+ -n, - -n)", re.compile(r"[+-]\s*-\s*\d")),
    ("template artifact (1x)", re.compile(r"(?<![\d.\\])1\s?x\b")),
    ("template artifact (+ 0 / 0x / x - 0)", re.compile(r"[+-]\s*0\s*[$,)]|\b0x\b|\(x - 0\)")),
    (
        "template artifact (1 euros)",
        re.compile(
            r"(?<![\d.,/])\b1 (euros|metres|meters|litres|liters|days|ones|tens|hundreds|"
            r"thousands|times|years|hours|minutes|seconds|grams|kilograms|centimetres|cups|pens|"
            r"apples|people|units)\b"
        ),
    ),
    ("stray space before punctuation", re.compile(r"\s[.,;!](\s|$)")),
]

#: Checked by hand: the stored answer doesn't match the question (garbled template text).
BAD_QUESTIONS: dict[str, str] = {
    "ccss_3_nf_a_2__g2": "garbled ('the point 1 over 6'), answer 0",
    "ccss_3_nf_a_2__g5": "garbled ('the point 1 over 4'), answer 0",
    "ccss_hsa_sse_b_4__g2": "total over 5 days is 121, stored answer 1",
}


def normalise_math(text: str) -> str:
    """`{{2}}` -> `{2}` inside $...$ (a template artifact; KaTeX renders both the same)."""

    def fix(m: re.Match[str]) -> str:
        s = m.group(0)
        while True:
            t = _DOUBLE_BRACE.sub(r"{\1}", s)
            if t == s:
                return t
            s = t

    return _MATH.sub(fix, text)


def quality_issues(q: dict[str, Any]) -> list[str]:
    """Reasons a question is malformed beyond lint (empty list = fine)."""
    text = q.get("text", {}).get("en", "")
    prose = _MATH.sub("M", text)
    out = [name for name, rx in QUALITY_RULES if rx.search(text if "artifact" in name else prose)]
    if q.get("id") in BAD_QUESTIONS:
        out.append("answer does not match the question")
    for m in _MATH.findall(text):
        if m.count("{") != m.count("}"):
            out.append("unbalanced braces in maths")
            break
    return out


def _template(text: str) -> str:
    return re.sub(r"\d+(?:\.\d+)?", "#", text)


def select(questions: list[dict[str, Any]], limit: int = MAX_PER_CONCEPT) -> list[dict[str, Any]]:
    """Best `limit` questions, deterministic: human, imported, template variety, bank order."""
    seen_tpl: Counter[str] = Counter()
    keyed = []
    for i, q in enumerate(questions):
        tpl = _template(q["text"]["en"])
        keyed.append(
            ((q.get("review") != "human", q.get("origin") != "imported", seen_tpl[tpl], i), q)
        )
        seen_tpl[tpl] += 1
    best = sorted(keyed, key=lambda kq: kq[0])[:limit]
    # Keep the bank order among the chosen ones.
    chosen = {id(q) for _, q in best}
    return [q for q in questions if id(q) in chosen]


# --- run ------------------------------------------------------------------------------------


def _counts() -> tuple[int, int, int]:
    graph = read_json(GRAPH_PATH, {"concepts": [], "min_questions": MIN_QUESTIONS})
    cs = graph["concepts"]
    covered = sum(c["questions"] >= graph["min_questions"] for c in cs)
    return len(cs), covered, sum(c["questions"] for c in cs)


def prune(write: bool) -> dict[str, Any]:
    from pipeline.v3.sources import all_concepts

    concepts = {c["id"]: c for c in all_concepts()}  # already merged
    banks: dict[str, dict[str, Any]] = {}
    for path in sorted(BANK_DIR.glob("*.json")):
        data = read_json(path)
        banks[data["concept"]] = data

    removed_files: list[str] = []
    moved = 0
    # 1-2. Move the questions of merged concepts to the kept concept.
    for drop in sorted(MERGES):
        if drop not in banks:
            continue
        keep = resolve(drop)
        if keep not in concepts:
            raise SystemExit(f"prune: merge target {keep} is not a concept")
        target = banks.setdefault(keep, {"concept": keep, "assessable": True, "questions": []})
        for q in banks[drop].get("questions", []):
            target["questions"].append({**q, "concept": keep})
            moved += 1
        if banks[drop].get("questions"):
            target["assessable"] = True
        del banks[drop]
        removed_files.append(drop)
    stale = [cid for cid in banks if cid not in concepts]
    if stale:
        raise SystemExit(f"prune: bank files for unknown concepts {stale}")

    # 3-4. Normalise, drop malformed, cap.
    reasons: Counter[str] = Counter()
    dropped_q: list[tuple[str, str]] = []
    capped = 0
    had = {cid: len(data.get("questions", [])) for cid, data in banks.items()}
    for cid, data in banks.items():
        level = concepts[cid]["level"]
        good = []
        seen_text: set[str] = set()
        for q in data.get("questions", []):
            q = {**q, "text": {k: normalise_math(v) for k, v in q["text"].items()}}
            issues = lint_question(q, level) + quality_issues(q)
            if q["text"]["en"] in seen_text:
                issues.append("duplicate text")
            if issues:
                reasons.update(i.split(" (")[0] for i in issues)
                dropped_q.append((q["id"], issues[0]))
                continue
            seen_text.add(q["text"]["en"])
            good.append(q)
        chosen = select(good)
        capped += len(good) - len(chosen)
        data["questions"] = chosen

    lost = sorted(
        cid for cid, data in banks.items() if len(data["questions"]) < MIN_QUESTIONS <= had[cid]
    )
    report = {
        "merged_concepts": len([d for d in MERGES if resolve(d) != d]),
        "bank_files_removed": removed_files,
        "questions_moved": moved,
        "malformed_dropped": len(dropped_q),
        "malformed_reasons": dict(reasons.most_common()),
        "over_cap_dropped": capped,
        "below_min_questions": lost,
        "dropped_examples": dropped_q[:15],
    }
    if write:
        for drop in removed_files:
            (BANK_DIR / f"{drop}.json").unlink(missing_ok=True)
        for cid, data in banks.items():
            write_json(BANK_DIR / f"{cid}.json", data)
        # Translations of merged concepts are no longer used by the build.
        for path in sorted(TRANSLATIONS.glob("*.json")):
            items = read_json(path, {})
            keep = {
                k: v
                for k, v in items.items()
                if not (k.startswith("concept:") and k.split(":")[1] in MERGES)
            }
            if len(keep) != len(items):
                write_json(path, keep)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="report only, write nothing")
    args = parser.parse_args(argv)
    before = _counts()
    report = prune(write=not args.check)
    for k, v in report.items():
        print(f"{k}: {v}", file=sys.stderr)
    if args.check:
        return 0
    from pipeline.v3 import build

    code = build.main([])
    after = _counts()
    print(
        f"concepts {before[0]} -> {after[0]}, covered {before[1]} -> {after[1]}, "
        f"questions {before[2]} -> {after[2]}",
        file=sys.stderr,
    )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
