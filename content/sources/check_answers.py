"""Recompute and check every answer in content/sources/questions.json (Edurism v2, B2).

Each item has an arithmetic expression in verify.json (kept out of content.json). This script
evaluates it with exact fractions (and sympy for equations), compares it with the stored answer,
and checks the contract hazards: lowest-terms fractions, answer_type, balanced `$` (currency is
`\\$`), no thousands separators in answers, key terms occurring literally in the text, one en text
per key-term id, allowed licences, https URLs, entries not duplicating questions.

Run from the repo root:  backend/.venv/Scripts/python content/sources/check_answers.py
Exit code 0 = all checks pass.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from fractions import Fraction
from math import gcd
from pathlib import Path

import sympy

HERE = Path(__file__).resolve().parent
ALLOWED_LICENSES = {
    "CC0",
    "CC0 1.0",
    "CC BY 3.0",
    "CC BY 4.0",
    "CC BY-SA 4.0",
    "MIT",
    "Public Domain",
    "US Public Domain",
}
ANSWER_RE = {
    "integer": re.compile(r"^-?\d+$"),
    "decimal": re.compile(r"^-?\d+\.\d+$"),
    "fraction": re.compile(r"^-?\d+/\d+$"),
}


def solve(expr: str, var: str = "x") -> Fraction:
    """Solve `expr = 0` for `var`; exactly one rational solution is required."""
    sym = sympy.Symbol(var)
    sols = sympy.solve(sympy.sympify(expr, locals={var: sym, "Rational": sympy.Rational}), sym)
    if len(sols) != 1 or not sols[0].is_rational:
        raise ValueError(f"expected one rational solution, got {sols}")
    return Fraction(int(sols[0].p), int(sols[0].q))


def parse_answer(answer: str) -> Fraction:
    return Fraction(answer)


def unescaped_dollars(text: str) -> int:
    return len(re.findall(r"(?<!\\)\$", text))


def check() -> list[str]:
    data = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    verify = json.loads((HERE / "verify.json").read_text(encoding="utf-8"))
    errors: list[str] = []
    term_text: dict[str, str] = {}
    items = [("question", q) for q in data["questions"]] + [("entry", e) for e in data["entries"]]
    ids = Counter(item["id"] for _, item in items)
    errors += [f"duplicate id {i}" for i, n in ids.items() if n > 1]

    for kind, item in items:
        iid, text, ans, atype = item["id"], item["text_en"], item["answer"], item["answer_type"]
        if kind == "question" and not iid.startswith(item["concept"] + "_"):
            errors.append(f"{iid}: id must be <concept>_<n>")
        if not ANSWER_RE[atype].match(ans):
            errors.append(f"{iid}: answer {ans!r} does not match answer_type {atype}")
        value = parse_answer(ans)
        lowest = f"{value.numerator}/{value.denominator}"
        if atype == "fraction" and (value.denominator == 1 or ans != lowest):
            errors.append(f"{iid}: fraction {ans!r} is not in lowest terms / not a proper fraction")
        expected = eval(  # noqa: S307 - trusted, repo-local verify expressions
            verify[iid],
            {
                "Fraction": Fraction,
                "gcd": gcd,
                "solve": solve,
                "__builtins__": {"len": len, "range": range, "sum": sum, "min": min},
            },
        )
        if Fraction(expected) != value:
            errors.append(f"{iid}: answer {ans} != recomputed {expected}")
        if unescaped_dollars(text) % 2:
            errors.append(f"{iid}: odd number of unescaped $ (currency must be \\$)")
        for term in item.get("key_terms", []):
            if term["text_en"].lower() not in text.lower():
                errors.append(f"{iid}: key term {term['text_en']!r} not in text")
            if term_text.setdefault(term["id"], term["text_en"]) != term["text_en"]:
                errors.append(f"{iid}: key term id {term['id']} has two en texts")
        if not 0 <= len(item.get("key_terms", [])) <= 3:
            errors.append(f"{iid}: 0-3 key terms allowed")
        src = item["source"]
        if src["license"] not in ALLOWED_LICENSES:
            errors.append(f"{iid}: licence {src['license']!r} not allowed")
        if not src["url"].startswith("https://"):
            errors.append(f"{iid}: url must be https")
        if src["adapted"] and not src.get("note"):
            errors.append(f"{iid}: adapted item needs a note")

    question_texts = {q["text_en"] for q in data["questions"]}
    for e in data["entries"]:
        if e["text_en"] in question_texts:
            errors.append(f"{e['id']}: entry duplicates a question")
        if (e["persona"], e["class_language"]) != ("learner", "de"):
            errors.append(f"{e['id']}: persona/class_language must be learner/de")
    if set(verify) != set(ids):
        errors.append("verify.json ids differ from questions.json ids")
    return errors


def main() -> int:
    errors = check()
    data = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    counts = Counter(q["concept"] for q in data["questions"])
    for concept, n in sorted(counts.items()):
        print(f"{concept:22} {n}{'  (< 2: gap)' if n < 2 else ''}")
    print(f"{len(data['questions'])} questions, {len(data['entries'])} entries")
    for e in errors:
        print("ERROR:", e)
    print("OK" if not errors else f"{len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
