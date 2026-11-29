"""Fill the question bank with short, text-only questions written by AI and checked in code.

    python -m pipeline.v3.generate_bank                      # every concept without a bank file
    python -m pipeline.v3.generate_bank --ids ccss_8_ee_c_7_b --force
    python -m pipeline.v3.generate_bank --level university --workers 8

Per concept, two Bedrock calls:

1. **Write.** The model returns question *templates*: a short text with {placeholders}, 2-3
   sets of values, and a sympy expression of the placeholders for the answer. The model never
   states an answer: code fills in the values and computes the exact answer with sympy.
2. **Check.** A second call sees the finished questions without our answers, solves each one
   and judges it (one concept, plain wording, no picture needed, one answer). A question is
   kept only if the judge accepts it and its own answer equals the computed answer exactly.

Code checks before the judge (pipeline.v3.lint): length, no reference to a figure, table or
picture, one question, balanced $...$ maths, key terms occur in the text, rational answer of a
sensible size, no duplicates. Output: content/bank/<concept id>.json (English; translations are
added by pipeline.v3.translate_bank). Every call's tokens are totalled at the end.
"""

from __future__ import annotations

import argparse
import itertools
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from fractions import Fraction
from typing import Any

from pipeline.answer import answers_equal, parse_answer
from pipeline.v3.common import BANK_DIR, LLM, SRC_EDURISM, read_json, write_json
from pipeline.v3.lint import answer_string, lint_question
from pipeline.v3.sources import all_concepts

MAX_PER_CONCEPT = 8

WRITE_SYSTEM = """You write short practice questions for a free maths learning app that finds \
which earlier concept a learner's understanding broke at. Each question checks exactly one \
concept, assuming its prerequisites are known. Many learners are still learning the language of \
their class, so wording must be short and plain.

Rules for every question template:
- One or two short sentences, at most 35 words, ending with one question or instruction. Speak \
to the learner ("Find ...", "What is ...").
- Text only. Never refer to a figure, diagram, picture, graph drawing, table, grid or anything \
"shown"; give every number in the text.
- Neutral everyday settings or plain calculations. No names of real people, brands or places.
- Exactly one correct answer, and it is a single number (integer, terminating decimal or \
fraction). No units in the answer, no ranges, no expressions with letters, no lists.
- Put formulas in inline LaTeX between single dollar signs, e.g. $\\frac{3}{4} + \\frac{1}{8}$, \
$f(x) = x^3$, $x^2 - 5x + 6 = 0$. Placeholders like {a} may appear inside the LaTeX. Do not \
write the money sign $ for currency: say "euros".
- If the answer is a fraction that is not a whole number and not a short decimal, the text \
says "Give the answer as a fraction."
- Do not include hints, the answer or the method.
- Write each text as one finished question. Never correct yourself inside a text (no "X is \
not used here. Instead, ..."): if a template doesn't work, write a different one.

Template fields:
- text: the question with placeholders in braces, e.g. "A rectangle is {a} m long and {b} m \
wide. What is its area in square metres?"
- variants: 2 or 3 objects mapping every placeholder to a number written as a string ("3", \
"2.5", "3/4"). Choose values so that the answer is a clean, small number.
- answer_expr: a sympy expression of the placeholders whose exact value is the answer, e.g. \
"a*b", "Rational(a, b) + Rational(c, d)", "3*a**2", "binomial(n, k)". Allowed: numbers, \
placeholders, + - * / ** ( ), Rational, binomial, factorial, gcd, lcm, Mod, Abs, Min, Max, \
sqrt (only when the result is rational). Do the mathematics in the expression: no derivatives \
or solving symbols, write the closed form (e.g. the derivative of x^3 at a is "3*a**2"; the \
solution of a*x + b = c is "(c - b)/a").
- key_terms: 0 to 3 subject words from the text a language learner may not know (e.g. \
denominator, area, slope), each word for word in the text; id = the English word in snake_case.

If the concept cannot be checked with a short question that has a single numeric answer (for \
example it is about explaining, drawing, constructing or proving), set assessable to false and \
give the reason."""

WRITE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "assessable": {"type": "boolean"},
        "reason": {"type": "string"},
        "templates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "variants": {
                        "type": "array",
                        "items": {"type": "object", "additionalProperties": {"type": "string"}},
                    },
                    "answer_expr": {"type": "string"},
                    "key_terms": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"id": {"type": "string"}, "text": {"type": "string"}},
                            "required": ["id", "text"],
                        },
                    },
                },
                "required": ["text", "variants", "answer_expr", "key_terms"],
            },
        },
    },
    "required": ["assessable", "templates"],
}

CHECK_SYSTEM = """You review practice questions for a maths learning app. For each question: \
first solve it yourself and give your exact numeric answer (integer, decimal or fraction a/b), \
then judge it. Accept only if ALL hold: it tests the given concept at the given level; it can be \
answered from the text alone (no picture, table or figure needed); it has exactly one numeric \
answer; it is short and in plain language; it reads as one finished question (no drafting \
remarks, corrections or alternatives such as "X is not used, instead..."); it does not give \
away the answer or the method; \
if the answer is a non-terminating fraction the text asks for a fraction."""

CHECK_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "reviews": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "n": {"type": "integer"},
                    "own_answer": {
                        "type": "string",
                        "description": "only your final number, e.g. 4, -2.5 or 16/3",
                    },
                    "accept": {"type": "boolean"},
                    "issue": {"type": "string"},
                },
                "required": ["n", "own_answer", "accept"],
            },
        }
    },
    "required": ["reviews"],
}

_PLACEHOLDER = re.compile(r"\{([A-Za-z][A-Za-z0-9_]*)\}")
_EXPR_CHARS = re.compile(r"^[A-Za-z0-9_+\-*/().,\s]*$")
_FUNCS = ("Rational", "binomial", "factorial", "gcd", "lcm", "Mod", "Abs", "Min", "Max", "sqrt")


def evaluate(expr: str, values: dict[str, Fraction]) -> Fraction | None:
    """Exact value of `expr` with the placeholder values, or None if not a finite rational."""
    import sympy  # pipeline-only dependency

    if not _EXPR_CHARS.match(expr) or "__" in expr or len(expr) > 300:
        return None
    names = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", expr))
    if not names <= set(values) | set(_FUNCS):
        return None
    local = {name: getattr(sympy, name) for name in _FUNCS}
    local.update({k: sympy.Rational(v.numerator, v.denominator) for k, v in values.items()})
    try:
        result = sympy.sympify(expr, locals=local)
        result = sympy.nsimplify(result) if not result.is_Rational else result
    except Exception:  # noqa: BLE001 - any sympy failure means "not usable"
        return None
    if not getattr(result, "is_Rational", False):
        return None
    return Fraction(int(result.p), int(result.q))


def _parse_value(text: str) -> Fraction | None:
    try:
        return Fraction(str(text).strip())
    except (ValueError, ZeroDivisionError):
        return None


def _fill(text: str, values: dict[str, str]) -> str | None:
    """Fill {name} for the variant's names only: other braces are LaTeX groups like x^{3}."""

    def sub(m: re.Match[str]) -> str:
        return values.get(m.group(1), m.group(0))

    return tidy_signs(_PLACEHOLDER.sub(sub, text))


_MATH_SEGMENT = re.compile(r"(?<!\\)\$(.+?)(?<!\\)\$")


def tidy_signs(text: str) -> str:
    """Inside $...$: `+ -3` -> `- 3`, `- -3` -> `+ 3`, coefficient `1x` -> `x`."""

    def fix(m: re.Match[str]) -> str:
        seg = m.group(1)
        seg = re.sub(r"\+\s*-\s*", "- ", seg)
        seg = re.sub(r"(?<![=(,^{])-\s*-\s*", "+ ", seg)
        seg = re.sub(r"(?<![\d.,}])\b1(?=[a-zA-Z]|\\lambda|\\pi|\()", "", seg)
        return f"${seg}$"

    return _MATH_SEGMENT.sub(fix, text)


_FRACTION_NOTE = "Give the answer as a fraction."
_NOTE = re.compile(r"\s*Give (?:your|the) answer as a fraction(?: if needed)?\.?", re.IGNORECASE)
_LAST_NUMBER = re.compile(r"[-\u2212]?\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?")


def own_answer_value(text: str) -> str:
    """The judge's final answer: after the last '=', else the last number in its text."""
    text = str(text).replace("\\frac{", "").strip()
    tail = text.rsplit("=", 1)[-1].strip().rstrip(".")
    if parse_answer(tail) is not None:
        return tail
    found = _LAST_NUMBER.findall(text)
    return found[-1].replace(" ", "") if found else ""


def instantiate(concept: dict, data: dict) -> tuple[list[dict], list[str]]:
    """Questions from the model's templates (answers computed here), plus rejection reasons."""
    out: list[dict] = []
    reasons: list[str] = []
    seen: set[str] = set()
    for t_index, tpl in enumerate(data.get("templates") or []):
        if not isinstance(tpl, dict):
            reasons.append(f"t{t_index}: not an object")
            continue
        text = str(tpl.get("text", ""))
        expr = str(tpl.get("answer_expr", ""))
        terms = [
            {"id": str(k.get("id", "")), "text": str(k.get("text", ""))}
            for k in tpl.get("key_terms") or []
            if isinstance(k, dict)
        ]
        for variant in (tpl.get("variants") or [])[:3]:
            if not isinstance(variant, dict):
                reasons.append(f"t{t_index}: variant is not an object")
                continue
            used = set(_PLACEHOLDER.findall(text)) | set(re.findall(r"[A-Za-z_]\w*", expr))
            raw = {str(k): str(v) for k, v in variant.items() if str(k) in used}
            values = {k: _parse_value(v) for k, v in raw.items()}
            if any(v is None for v in values.values()):
                reasons.append(f"t{t_index}: bad value in {raw}")
                continue
            filled = _fill(text, raw)
            if filled is None:
                reasons.append(f"t{t_index}: placeholder without value")
                continue
            answer = evaluate(expr, values)  # type: ignore[arg-type]
            if answer is None:
                reasons.append(f"t{t_index}: answer_expr {expr!r} is not a rational value")
                continue
            ans, ans_type = answer_string(answer)
            # The format note is ours: only (and always) on answers that need a fraction.
            filled = _NOTE.sub("", filled).rstrip()
            if ans_type == "fraction":
                filled = f"{filled} {_FRACTION_NOTE}"
            q = {
                "text": {"en": filled},
                "answer": ans,
                "answer_type": ans_type,
                "key_terms": [{"id": k["id"], "text": {"en": k["text"]}} for k in terms if k["id"]],
            }
            problems = lint_question(q, concept["level"])
            if problems:
                reasons.append(f"t{t_index}: " + "; ".join(problems))
                continue
            key = re.sub(r"\s+", " ", filled.lower())
            if key in seen:
                continue
            seen.add(key)
            q["_template"] = t_index
            out.append(q)
    return out, reasons


def _concept_prompt(concept: dict, names: dict[str, str]) -> str:
    pre = ", ".join(names.get(p, p) for p in concept["prereqs"][:8]) or "(none)"
    return (
        f"Level: {concept['level'].replace('_', ' ')}\n"
        f"Concept: {concept['name']['en']}\n"
        f"What it means: {concept['statement']['en']}\n"
        f"Prerequisites the learner already has: {pre}\n\n"
        "Write 5 different templates (different situations or forms), each with 2 or 3 variants."
    )


def _review(llm: LLM, concept: dict, questions: list[dict]) -> tuple[list[dict], list[str]]:
    """(accepted questions, the judge's issues with the rejected ones)."""
    if not questions:
        return [], []
    listing = "\n".join(f"{i}. {q['text']['en']}" for i, q in enumerate(questions))
    prompt = (
        f"Level: {concept['level'].replace('_', ' ')}\nConcept: {concept['name']['en']}\n"
        f"What it means: {concept['statement']['en']}\n\nQuestions:\n{listing}"
    )
    data = llm(prompt, CHECK_SCHEMA, tool="submit_reviews", system=CHECK_SYSTEM, label="check")
    verdicts = {r.get("n"): r for r in data.get("reviews") or []}
    kept: list[dict] = []
    issues: list[str] = []
    for i, q in enumerate(questions):
        v = verdicts.get(i)
        if not v or not v.get("accept"):
            issues.append(f"{q['text']['en']} -> {(v or {}).get('issue', 'rejected')}")
            continue
        if not answers_equal(own_answer_value(v.get("own_answer", "")), q["answer"]):
            issues.append(f"{q['text']['en']} -> your answer_expr gives {q['answer']}, wrong")
            continue
        kept.append(q)
    return kept, issues


def _pick(questions: list[dict], cap: int, seed: str) -> list[dict]:
    """Up to `cap` questions, spread over templates (round robin), in a stable shuffled order."""
    by_template: dict[int, list[dict]] = {}
    for q in questions:
        by_template.setdefault(q["_template"], []).append(q)
    ordered = [
        q for group in itertools.zip_longest(*by_template.values()) for q in group if q is not None
    ][:cap]
    random.Random(seed).shuffle(ordered)
    return ordered


#: A second write round runs when fewer questions than this survive the first one.
TARGET_KEPT = 5


def generate_concept(llm: LLM, concept: dict, names: dict[str, str]) -> dict:
    prompt = _concept_prompt(concept, names)
    kept: list[dict] = []
    candidates: list[dict] = []
    reasons: list[str] = []
    for round_no in range(2):
        data = llm(
            prompt,
            WRITE_SCHEMA,
            tool="submit_templates",
            system=WRITE_SYSTEM,
            max_tokens=5000,
            label="write",
        )
        if not data.get("assessable", True) and not data.get("templates"):
            if round_no == 0:
                return {
                    "concept": concept["id"],
                    "assessable": False,
                    "reason": str(data.get("reason", "")),
                    "questions": [],
                }
            break
        got, why = instantiate(concept, data)
        for q in got:
            q["_template"] += 100 * round_no
        ok, issues = _review(llm, concept, got)
        candidates += got
        reasons += why
        seen = {q["text"]["en"] for q in kept}
        kept += [q for q in ok if q["text"]["en"] not in seen]
        if len(kept) >= TARGET_KEPT:
            break
        feedback = "\n".join(f"- {x}" for x in (why + issues)[:12])
        prompt = (
            _concept_prompt(concept, names)
            + "\n\nAn earlier attempt had these problems; avoid them and use new situations:\n"
            + feedback
        )
    picked = _pick(kept, MAX_PER_CONCEPT, concept["id"])
    questions = []
    for n, q in enumerate(picked, start=1):
        q.pop("_template", None)
        questions.append(
            {
                "id": f"{concept['id']}__g{n}",
                "concept": concept["id"],
                **q,
                "translation_status": {"en": "human"},
                "source_id": SRC_EDURISM,
                "origin": "generated",
                "review": "auto",
            }
        )
    return {
        "concept": concept["id"],
        "assessable": True,
        "stats": {
            "candidates": len(candidates),
            "rejected_by_code": len(reasons),
            "accepted_by_check": len(kept),
        },
        "questions": questions,
    }


def merge_bank(concept_id: str, generated: dict) -> dict:
    """Keep imported (curated) questions already in the file; replace the generated ones."""
    path = BANK_DIR / f"{concept_id}.json"
    old = read_json(path, {"concept": concept_id, "questions": []})
    imported = [q for q in old.get("questions", []) if q.get("origin") == "imported"]
    out = {k: v for k, v in generated.items() if k != "questions"}
    out["questions"] = imported + generated["questions"]
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--ids", action="append", default=[], help="concept id (repeatable)")
    parser.add_argument("--level", choices=["school", "high_school", "university"])
    parser.add_argument("--force", action="store_true", help="regenerate existing files")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args(argv)

    concepts = all_concepts()
    names = {c["id"]: c["name"]["en"] for c in concepts}
    todo = [
        c
        for c in concepts
        if (not args.ids or c["id"] in args.ids)
        and (not args.level or c["level"] == args.level)
        and (
            args.force
            or not any(
                q.get("origin") == "generated"
                for q in read_json(BANK_DIR / f"{c['id']}.json", {}).get("questions", [])
            )
            and "assessable" not in read_json(BANK_DIR / f"{c['id']}.json", {})
        )
    ]
    if args.limit:
        todo = todo[: args.limit]
    print(f"bank: {len(todo)} concepts to generate", file=sys.stderr)
    llm = LLM()
    done = failed = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(generate_concept, llm, c, names): c for c in todo}
        for fut in as_completed(futures):
            c = futures[fut]
            try:
                result = fut.result()
            except Exception as exc:  # noqa: BLE001 - one concept failing must not stop the run
                failed += 1
                print(f"bank: {c['id']} failed: {exc}", file=sys.stderr)
                continue
            write_json(BANK_DIR / f"{c['id']}.json", merge_bank(c["id"], result))
            done += 1
            n = len(result["questions"])
            print(f"bank: [{done}/{len(todo)}] {c['id']}: {n} questions", file=sys.stderr)
    print(f"bank: done {done}, failed {failed}; tokens {llm.totals.as_dict()}", file=sys.stderr)
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
