"""Generate English diagnosis questions with Bedrock, validated in code.

UNUSED IN V2: v2 content is curated only (cited, openly licensed questions; no AI-written
maths content). Kept for reference and for its tests; pipeline.build_v2 never calls it and
never reads pipeline/out/questions_en.json.

Usage (from backend/):
    python -m pipeline.generate_questions                 # gap-fill: top up to 3 per concept
    python -m pipeline.generate_questions --all           # every concept, fewest questions first
    python -m pipeline.generate_questions --concepts frac_div,lin_eq --add 2
    python -m pipeline.generate_questions --dry-run       # plan + token estimate, no calls

Reads concepts and existing questions from the content file, asks Bedrock (forced tool) for new
questions per concept, and keeps only questions that pass every check:
  - JSON schema of the tool input (schemas.GENERATED_QUESTION_SCHEMA);
  - answer parses (pipeline.answer) and matches answer_type; mistakes parse and differ from it
    (the same functions pipeline.validate uses for content.json);
  - solution_expr is plain arithmetic, parsed safely with sympy, and equals the answer exactly;
  - the text is sane (balanced $...$, has numbers, not too long, no links or charity names,
    not a duplicate).
A concept's rejected questions are regenerated once (one retry call with the reasons).

Writes pipeline/out/questions_en.json (keeps solution_expr; build_content.py drops it) and a run
log under pipeline/out/logs/. Question ids are <concept>_g<N> and never reuse an existing id.
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from pipeline import bedrock
from pipeline.common import (
    DEFAULT_CONTENT,
    GENERATED_ID,
    OUT_DIR,
    QUESTIONS_EN,
    all_items,
    diagnosis_counts,
    estimate_tokens,
    glossary_for,
    load_json,
    load_prompt,
    render,
    setup_logging,
    term_in_text,
    write_json,
    write_run_log,
)
from pipeline.schemas import (
    GENERATE_TOOL_DESCRIPTION,
    GENERATE_TOOL_NAME,
    GENERATE_TOOL_SCHEMA,
    GENERATED_QUESTION_SCHEMA,
)
from pipeline.validate import Report, check_answer, check_mistakes, math_segments

log = logging.getLogger("pipeline.generate")

GENERATE_MAX_TOKENS = 2500
EXPECTED_OUTPUT_TOKENS_PER_QUESTION = 220  # for --dry-run estimates only

LEVELS = {
    0: "about 10-12 years old, end of primary school",
    1: "about 11-13 years old, lower secondary school",
    2: "about 12-14 years old, lower secondary school",
    3: "about 13-15 years old, secondary school",
    4: "about 15-17 years old, upper secondary school",
    5: "about 16-18 years old, upper secondary school (calculus)",
    6: "about 17-19 years old, final years of school or first year of university",
}


def level_for(layer: int) -> str:
    return LEVELS.get(layer, LEVELS[6] if layer > 6 else LEVELS[0])


# ----------------------------------------------------------------------------- safe arithmetic

MAX_EXPR_LEN = 120
MAX_EXPONENT = 12
MAX_LITERAL_DIGITS = 12
MAX_RESULT = Fraction(10**12)
MAX_BITS = 256  # bound on intermediate numerators/denominators
_EXPR_CHARS = re.compile(r"^[0-9+\-*/().\s]+$")


class UnsafeExpression(ValueError):
    """solution_expr is not plain, bounded arithmetic."""


def _safe_globals() -> dict[str, Any]:
    import sympy

    # Only the constructors that auto_number/rationalize and evaluate=False emit. No builtins.
    return {
        "__builtins__": {},
        "Integer": sympy.Integer,
        "Float": sympy.Float,
        "Rational": sympy.Rational,
        "Add": sympy.Add,
        "Mul": sympy.Mul,
        "Pow": sympy.Pow,
    }


def _to_fraction(node: Any) -> Fraction:
    import sympy

    if isinstance(node, sympy.Rational):  # Integer, Rational, and singletons like Half, One
        p, q = int(node.p), int(node.q)
        if len(str(abs(p))) > MAX_LITERAL_DIGITS or len(str(q)) > MAX_LITERAL_DIGITS:
            raise UnsafeExpression("number too large")
        return Fraction(p, q)
    if isinstance(node, sympy.Add):
        return sum((_to_fraction(a) for a in node.args), Fraction(0))
    if isinstance(node, sympy.Mul):
        out = Fraction(1)
        for a in node.args:
            out *= _to_fraction(a)
            if max(out.numerator.bit_length(), out.denominator.bit_length()) > MAX_BITS:
                raise UnsafeExpression("intermediate result too large")
        return out
    if isinstance(node, sympy.Pow):
        base, exp = _to_fraction(node.args[0]), _to_fraction(node.args[1])
        if exp.denominator != 1 or abs(exp) > MAX_EXPONENT:
            raise UnsafeExpression(f"exponent {exp} is not a small integer")
        if base == 0 and exp < 0:
            raise UnsafeExpression("division by zero")
        size = max(base.numerator.bit_length(), base.denominator.bit_length())
        if size * abs(int(exp)) > MAX_BITS:
            raise UnsafeExpression("intermediate result too large")
        return base ** int(exp)
    raise UnsafeExpression(f"{type(node).__name__} is not plain arithmetic")


def evaluate_solution_expr(expr: Any) -> Fraction:
    """Exact value of a plain arithmetic expression, parsed with sympy without running code.

    Only digits, a decimal dot, + - * / ** ^ and parentheses are allowed, checked BEFORE sympy
    sees the string, so names like __import__ never reach the parser. The parse runs with
    evaluate=False and an empty namespace; the tree is then evaluated here with Fractions,
    with bounded literals and exponents (no 9**9**9).
    """
    from sympy.parsing.sympy_parser import auto_number, parse_expr, rationalize

    if not isinstance(expr, str) or not expr.strip():
        raise UnsafeExpression("empty")
    if len(expr) > MAX_EXPR_LEN:
        raise UnsafeExpression("too long")
    s = expr.replace("^", "**").replace("−", "-").replace("×", "*").replace("÷", "/")
    if not _EXPR_CHARS.match(s):
        raise UnsafeExpression("only digits, . + - * / ** and parentheses are allowed")
    if "//" in s or "***" in s:
        raise UnsafeExpression("unsupported operator")
    try:
        tree = parse_expr(
            s,
            local_dict={},
            global_dict=_safe_globals(),
            transformations=(auto_number, rationalize),
            evaluate=False,
        )
    except Exception as exc:  # SyntaxError, TokenError, TypeError... all mean "not arithmetic"
        raise UnsafeExpression(f"can't parse: {type(exc).__name__}") from exc
    try:
        value = _to_fraction(tree)
    except ZeroDivisionError as exc:
        raise UnsafeExpression("division by zero") from exc
    if abs(value.numerator) > MAX_RESULT or value.denominator > MAX_RESULT:
        raise UnsafeExpression("result too large")
    return value


# ----------------------------------------------------------------------------- checks

_BANNED = re.compile(
    r"https?://|www\.|\bcharit(y|ies)\b|\bhackathon\b|\bedurism\b|lorem ipsum|\banswer\s*:",
    re.IGNORECASE,
)
MAX_WORDS = 60


def normalize_text(text: str) -> str:
    return " ".join(text.casefold().split())


def text_problems(text: str) -> list[str]:
    problems = []
    if math_segments(text) is None:
        problems.append("unbalanced $ in text (inline math must be $...$)")
    if not re.search(r"[0-9]", text):
        problems.append("text has no numbers")
    if len(text.split()) > MAX_WORDS:
        problems.append(f"text longer than {MAX_WORDS} words")
    if "\n\n" in text:
        problems.append("text has blank lines")
    if m := _BANNED.search(text):
        problems.append(f"text contains {m.group(0)!r}")
    return problems


def _report_errors(report: Report) -> list[str]:
    return [re.sub(r"^\[[^\]]*\]\s*", "", e) for e in report.errors]


_SCHEMA_VALIDATOR = Draft202012Validator(GENERATED_QUESTION_SCHEMA)


def check_question(raw: Any, existing_texts: set[str]) -> list[str]:
    """Every reason to reject one generated question (empty list = accepted)."""
    errors = sorted(_SCHEMA_VALIDATOR.iter_errors(raw), key=lambda e: list(map(str, e.path)))
    if errors:
        return [
            f"schema: {'/'.join(map(str, e.path)) or '(root)'}: {e.message}" for e in errors[:5]
        ]
    text = raw["text"].strip()
    problems = text_problems(text)
    if normalize_text(text) in existing_texts:
        problems.append("duplicate of an existing question")

    report = Report()
    answer = raw["answer"].strip()
    value = check_answer(report, "q", answer, raw["answer_type"])
    check_mistakes(report, "q", raw["mistakes"], value)
    problems += _report_errors(report)

    try:
        expr_value = evaluate_solution_expr(raw["solution_expr"])
    except UnsafeExpression as exc:
        problems.append(f"solution_expr rejected: {exc}")
    else:
        if value is not None and expr_value != value:
            problems.append(f"solution_expr equals {expr_value}, but answer is {answer}")
    return problems


def normalize_key_terms(
    terms: list[dict], text: str, glossary: dict[str, str]
) -> tuple[list[dict], list[str]]:
    """Make key terms consistent with the app-wide glossary; drop terms not in the text.

    The validator requires one text per key-term id across all content, so known ids take the
    glossary word, a known word takes its glossary id, and new terms join the glossary.
    """
    by_word = {w.casefold(): tid for tid, w in glossary.items()}
    out: list[dict] = []
    notes: list[str] = []
    seen: set[str] = set()
    for term in terms:
        tid, word = term["id"], term["text"].strip()
        if tid in glossary:
            word = glossary[tid]
        elif word.casefold() in by_word:
            tid = by_word[word.casefold()]
            word = glossary[tid]
        if tid in seen:
            continue
        if not term_in_text(word, text):
            notes.append(f"dropped key term {tid!r} ({word!r}): not in the text")
            continue
        seen.add(tid)
        out.append({"id": tid, "text": {"en": word}})
    for term in out:
        glossary.setdefault(term["id"], term["text"]["en"])
    return out, notes


# ----------------------------------------------------------------------------- planning


def plan_generation(
    content: dict,
    generated: list[dict],
    *,
    concepts: list[str] | None = None,
    all_concepts: bool = False,
    per_concept: int = 3,
    add: int | None = None,
) -> list[tuple[str, int]]:
    """[(concept_id, how many to generate)], gap-fill concepts (fewest questions) first."""
    order = [c["id"] for c in content["concepts"]]
    counts = diagnosis_counts(content, generated)
    if concepts:
        unknown = [c for c in concepts if c not in counts]
        if unknown:
            raise ValueError(f"unknown concept ids: {unknown}")
        selected = [c for c in order if c in set(concepts)]
    elif all_concepts:
        selected = list(order)
    else:
        selected = [c for c in order if counts[c] < per_concept]
    selected.sort(key=lambda c: counts[c])  # stable: fewest first, then map order
    plan = []
    for cid in selected:
        n = add if add is not None else per_concept - counts[cid]
        if n > 0:
            plan.append((cid, n))
    return plan


def next_generated_id(concept: str, used_ids: set[str]) -> str:
    n = 1 + max(
        (int(m["n"]) for i in used_ids if (m := GENERATED_ID.match(i)) and m["concept"] == concept),
        default=0,
    )
    qid = f"{concept}_g{n}"
    used_ids.add(qid)
    return qid


def sort_generated(questions: list[dict], concept_order: list[str]) -> list[dict]:
    index = {c: i for i, c in enumerate(concept_order)}

    def key(q: dict) -> tuple[int, str, int]:
        m = GENERATED_ID.match(q["id"])
        return (index.get(q["concept"], len(index)), q["concept"], int(m["n"]) if m else 0)

    return sorted(questions, key=key)


# ----------------------------------------------------------------------------- prompts


def build_prompt(
    concept: dict,
    concepts_by_id: dict[str, dict],
    existing: list[dict],
    glossary: dict[str, str],
    count: int,
    feedback: list[str] = (),
) -> str:
    prereqs = ", ".join(
        f"{concepts_by_id[p]['name']['en']} ({p})"
        for p in concept["prereqs"]
        if p in concepts_by_id
    )
    lines = [
        f"- {q['text'].get('en', '')} (answer: {q['answer']})"
        for q in existing
        if q["text"].get("en")
    ][:6]
    fb = ""
    if feedback:
        fb = (
            "\nYour previous questions were rejected for these reasons; avoid them:\n"
            + "\n".join(f"- {r}" for r in feedback[:8])
            + "\n"
        )
    return render(
        load_prompt("generate_user.txt"),
        count=str(count),
        concept_name=concept["name"]["en"],
        concept_id=concept["id"],
        prereqs=prereqs or "nothing (a starting concept)",
        level=level_for(concept["layer"]),
        existing="\n".join(lines) or "(none yet)",
        glossary="\n".join(f"- {k}: {v}" for k, v in sorted(glossary.items())) or "(none yet)",
        feedback=fb,
        tool_name=GENERATE_TOOL_NAME,
    )


# ----------------------------------------------------------------------------- run


@dataclass
class RunState:
    content: dict
    generated: list[dict]
    glossary: dict[str, str]
    used_ids: set[str]
    client: Any = None
    model_id: str | None = None
    region: str | None = None
    temperature: float = 0.7
    totals: bedrock.UsageTotals = field(default_factory=bedrock.UsageTotals)
    rejects: list[dict] = field(default_factory=list)
    failures: list[dict] = field(default_factory=list)
    notes: list[dict] = field(default_factory=list)
    accepted: list[str] = field(default_factory=list)


def _call(state: RunState, prompt: str, label: str) -> list[Any] | None:
    try:
        data, usage = bedrock.converse_structured(
            prompt,
            GENERATE_TOOL_SCHEMA,
            tool_name=GENERATE_TOOL_NAME,
            tool_description=GENERATE_TOOL_DESCRIPTION,
            system=load_prompt("generate_system.txt"),
            client=state.client,
            model_id=state.model_id,
            region=state.region,
            max_tokens=GENERATE_MAX_TOKENS,
            temperature=state.temperature,
        )
    except bedrock.StructuredOutputError as exc:
        if exc.usage:
            state.totals.add(exc.usage, label)
        state.rejects.append({"call": label, "reasons": [str(exc)]})
        return []
    state.totals.add(usage, label)
    items = data.get("questions")
    return items if isinstance(items, list) else []


def generate_for_concept(state: RunState, concept_id: str, count: int) -> list[dict]:
    concepts_by_id = {c["id"]: c for c in state.content["concepts"]}
    concept = concepts_by_id[concept_id]
    existing = [
        q for q in [*state.content["questions"], *state.generated] if q["concept"] == concept_id
    ]
    existing_texts = {normalize_text(q["text"]["en"]) for q in existing if "en" in q["text"]}
    accepted: list[dict] = []
    feedback: list[str] = []

    for attempt in (1, 2):  # one regeneration retry for the rejected items
        need = count - len(accepted)
        if need <= 0:
            break
        label = f"{concept_id}#{attempt}"
        prompt = build_prompt(
            concept, concepts_by_id, existing + accepted, state.glossary, need, feedback
        )
        try:
            items = _call(state, prompt, label)
        except bedrock.BedrockConfigError:
            raise
        except bedrock.BedrockError as exc:
            state.totals.failed_calls += 1
            state.failures.append({"concept": concept_id, "call": label, "error": str(exc)})
            log.error("%s: %s", label, exc)
            break
        feedback = []
        for raw in items:
            if len(accepted) >= count:
                break
            problems = check_question(raw, existing_texts)
            if problems:
                text = raw.get("text") if isinstance(raw, dict) else None
                state.rejects.append({"call": label, "text": text, "reasons": problems})
                feedback += problems
                continue
            terms, notes = normalize_key_terms(
                raw["key_terms"], raw["text"].strip(), state.glossary
            )
            qid = next_generated_id(concept_id, state.used_ids)
            if notes:
                state.notes.append({"id": qid, "notes": notes})
            q: dict[str, Any] = {
                "id": qid,
                "concept": concept_id,
                "answer": raw["answer"].strip(),
                "answer_type": raw["answer_type"],
                "text": {"en": raw["text"].strip()},
            }
            if terms:
                q["key_terms"] = terms
            q["mistakes"] = [
                {"answer": m["answer"].strip(), "misconception": m["misconception"]}
                for m in raw["mistakes"]
            ]
            q["translation_status"] = {"en": "machine"}
            q["solution_expr"] = raw["solution_expr"].strip()
            q["model_id"] = bedrock.resolve_model_id(state.model_id)
            accepted.append(q)
            existing_texts.add(normalize_text(q["text"]["en"]))
        if len(items) < need and len(accepted) < count:
            feedback.append(f"you returned {len(items)} question(s) but {need} were asked for")
    if len(accepted) < count:
        log.warning("%s: %d of %d questions accepted", concept_id, len(accepted), count)
    state.accepted += [q["id"] for q in accepted]
    return accepted


def load_generated(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = load_json(path)
    return list(data.get("questions", []))


def dry_run_report(state: RunState, plan: list[tuple[str, int]]) -> str:
    concepts_by_id = {c["id"]: c for c in state.content["concepts"]}
    system = load_prompt("generate_system.txt")
    import json

    schema_tokens = estimate_tokens(json.dumps(GENERATE_TOOL_SCHEMA))
    lines = ["concept               new  est. input tokens  est. output tokens"]
    total_in = total_out = 0
    for cid, n in plan:
        existing = [
            q for q in [*state.content["questions"], *state.generated] if q["concept"] == cid
        ]
        prompt = build_prompt(concepts_by_id[cid], concepts_by_id, existing, state.glossary, n)
        tin = estimate_tokens(system) + estimate_tokens(prompt) + schema_tokens + 300
        tout = 60 + n * EXPECTED_OUTPUT_TOKENS_PER_QUESTION
        total_in, total_out = total_in + tin, total_out + tout
        lines.append(f"{cid:<20} {n:>4}  {tin:>17}  {tout:>18}")
    lines.append(
        f"{len(plan)} call(s) without retries; about {total_in} input + {total_out} output tokens "
        "(+ up to the same again if every question needed its one retry)."
    )
    return "\n".join(lines)


def run(args: argparse.Namespace, client: Any = None) -> int:
    content = load_json(args.content)
    out_path = Path(args.out_dir) / QUESTIONS_EN
    generated = [] if args.fresh else load_generated(out_path)
    previous_ids = {q["id"] for q in load_generated(out_path)}
    concepts = [c.strip() for c in args.concepts.split(",")] if args.concepts else None
    try:
        plan = plan_generation(
            content,
            generated,
            concepts=concepts,
            all_concepts=args.all,
            per_concept=args.per_concept,
            add=args.add,
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    items = all_items(content) + generated
    state = RunState(
        content=content,
        generated=generated,
        glossary=glossary_for(items, "en"),
        used_ids={i["id"] for i in all_items(content)} | previous_ids,
        client=client,
        model_id=args.model_id,
        region=args.region,
        temperature=args.temperature,
    )
    if not plan:
        print("Nothing to generate: every selected concept already has enough questions.")
        return 0
    if args.dry_run:
        print(dry_run_report(state, plan))
        if args.show_prompt:
            cid, n = plan[0]
            by_id = {c["id"]: c for c in content["concepts"]}
            print("\n--- system ---\n" + load_prompt("generate_system.txt"))
            print("--- user ---\n" + build_prompt(by_id[cid], by_id, [], state.glossary, n))
        return 0

    try:
        bedrock.resolve_model_id(args.model_id)
    except bedrock.BedrockConfigError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    order = [c["id"] for c in content["concepts"]]
    shortfall: dict[str, int] = {}
    for cid, n in plan:
        new = generate_for_concept(state, cid, n)
        state.generated = sort_generated(state.generated + new, order)
        if len(new) < n:
            shortfall[cid] = n - len(new)
        write_json(out_path, {"version": 1, "questions": state.generated})  # save progress

    log_path = write_run_log(
        args.out_dir,
        "generate",
        {
            "kind": "generate",
            "model_id": bedrock.resolve_model_id(args.model_id),
            "plan": [{"concept": c, "count": n} for c, n in plan],
            "accepted": state.accepted,
            "shortfall": shortfall,
            "rejects": state.rejects,
            "failures": state.failures,
            "key_term_notes": state.notes,
            "usage": state.totals.as_dict(),
        },
    )
    t = state.totals
    print(
        f"accepted {len(state.accepted)} question(s), rejected {len(state.rejects)}, "
        f"{t.calls} call(s), {t.input_tokens} input + {t.output_tokens} output tokens. "
        f"Wrote {out_path} and {log_path}"
    )
    if shortfall:
        print(f"short of the target: {shortfall} (run again to top up)", file=sys.stderr)
        return 2
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python -m pipeline.generate_questions",
        description="Generate English diagnosis questions with Bedrock (validated in code).",
    )
    p.add_argument(
        "--content",
        type=Path,
        default=DEFAULT_CONTENT,
        help="content file to read concepts and existing questions from",
    )
    p.add_argument("--out-dir", type=Path, default=OUT_DIR, help="pipeline output directory")
    sel = p.add_mutually_exclusive_group()
    sel.add_argument("--concepts", help="comma-separated concept ids (default: gap-fill)")
    sel.add_argument("--all", action="store_true", help="every concept, fewest questions first")
    p.add_argument(
        "--per-concept",
        type=int,
        default=3,
        help="top each selected concept up to this many diagnosis questions",
    )
    p.add_argument(
        "--add",
        type=int,
        default=None,
        help="instead of topping up, generate exactly N new questions per concept",
    )
    p.add_argument(
        "--fresh",
        action="store_true",
        help="discard earlier generated questions (ids are still never reused)",
    )
    p.add_argument("--model-id", default=None, help="overrides BEDROCK_MODEL_ID")
    p.add_argument("--region", default=None, help="overrides AWS_REGION (default eu-central-1)")
    p.add_argument("--temperature", type=float, default=0.7)
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="print the plan and token estimate; no Bedrock calls, no writes",
    )
    p.add_argument("--show-prompt", action="store_true", help="with --dry-run: print one prompt")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None, client: Any = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    return run(args, client=client)


if __name__ == "__main__":
    sys.exit(main())
