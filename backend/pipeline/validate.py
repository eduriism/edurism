"""Validate content/content.json against the data contract (docs/DECISIONS.md).

Usage (from backend/):
    python -m pipeline.validate ../content/content.json [--schema ../content/schema.json]

Checks:
  1. JSON Schema (content/schema.json, draft 2020-12).
  2. Unique ids; every referenced concept / prereq / repair exercise exists.
  3. No prerequisite cycles; every prereq sits on a lower layer than the concept.
  4. Every answer, attempt and mistake parses (pipeline.answer) and matches its answer_type.
  5. translation_status covers exactly the languages in text.
  6. Key terms: text in every language of the item, same text for the same id everywhere.
  7. Every language version of a text has the same $...$ math and the same numbers as the
     reference language (the entry's class language, else de, else en).
  8. Sources: any `source` needs a name, an https url, `adapted` and an allowed licence
     (ALLOWED_LICENSES; nothing NC or ND; no banned source).
  9. Topics: every topic names an existing entry, once.
 10. v2 content (version "2.x"): every concept, question and entry has a `source`; concept id =
     "ccss_" + normalized source.code; question id = <concept>_<n>; entries have an answer;
     every entry has a topic; every concept has >= 2 questions and lies on an entry's route;
     translation_status.en is "human" (questions, entries, concepts and topics, which all need
     a translation_status); English is the reference language for numbers/math; concepts carry
     source.code and source.statement and are not adapted; an adapted source explains how in
     source.note.
 11. Every non-English text of a question, entry, concept name/statement and topic title passes
     the translation checks the pipeline and the live /translate use
     (app.text_checks.translation_problems, against the English text, key terms and answer).

Exit code 0 when valid, 1 otherwise. Errors name the failing id.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from app.text_checks import math_segments, numbers_in, prose_problems, translation_problems
from pipeline.answer import normalize, parse_answer

_KIND = {"concepts": "concept", "questions": "question", "entries": "entry", "repairs": "repair"}

# Licence strings allowed in sources (v2 build contract 7b.7). Anything non-commercial (NC) or
# no-derivatives (ND) is out, and so are sources whose terms conflict with Edurism (contract 2).
ALLOWED_LICENSES = frozenset(
    {
        "CC0",
        "CC0 1.0",
        "CC BY 3.0",
        "CC BY 4.0",
        "CC BY-SA 4.0",
        "MIT",
        "Public Domain",
        "US Public Domain",
    }
)
_FORBIDDEN_LICENSE = re.compile(r"\b(?:NC|ND)\b|non-?commercial|no-?deriv", re.IGNORECASE)
_BANNED_SOURCE = re.compile(
    r"tasks\.illustrativemathematics\.org|engageny|eureka\s*math|greatminds\.org|openstax"
    r"|\beedi\b|khanacademy|khan academy|\bck-?12\b|assistments|artofproblemsolving|\bAoPS\b",
    re.IGNORECASE,
)
_URL = re.compile(r"^https://\S+$")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")
MIN_QUESTIONS_PER_CONCEPT = 2


def ccss_id(code: str) -> str:
    """Concept id for a standard code: 7.SP.C.5 -> ccss_7_sp_c_5, HSS-CP.A.3 -> ccss_hss_cp_a_3."""
    return "ccss_" + _NON_ALNUM.sub("_", code.lower()).strip("_")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, where: str, message: str) -> None:
        self.errors.append(f"[{where}] {message}")

    def warn(self, where: str, message: str) -> None:
        self.warnings.append(f"[{where}] {message}")


# --------------------------------------------------------------------------- schema


def schema_errors(data: Any, schema: dict) -> list[str]:
    validator = Draft202012Validator(schema)
    out = []
    for err in sorted(validator.iter_errors(data), key=lambda e: list(map(str, e.absolute_path))):
        path = "/".join(str(p) for p in err.absolute_path) or "(root)"
        where = _describe_path(data, list(err.absolute_path))
        out.append(f"[schema {where}] {path}: {err.message}")
    return out


def _describe_path(data: Any, path: list) -> str:
    """Turn ['questions', 3, 'answer'] into 'question frac_add_1' when an id is available."""
    if len(path) >= 2 and isinstance(path[0], str) and isinstance(path[1], int):
        try:
            item = data[path[0]][path[1]]
        except (KeyError, IndexError, TypeError):
            return path[0]
        kind = _KIND.get(path[0], path[0])
        if isinstance(item, dict):
            ident = item.get("id") or item.get("concept")
            if isinstance(ident, str):
                return f"{kind} {ident}"
        return f"{kind} #{path[1]}"
    return "content"


# --------------------------------------------------------------------------- text helpers


def _fmt(counter: Counter) -> str:
    return "[" + ", ".join(str(x) for x in sorted(counter.elements())) + "]"


def reference_lang(langs: list[str], preferred: str | None = None) -> str:
    for candidate in (preferred, "de", "en"):
        if candidate and candidate in langs:
            return candidate
    return sorted(langs)[0]


def check_localized(
    report: Report, where: str, field: str, texts: dict[str, str], preferred: str | None = None
) -> None:
    langs = list(texts)
    ref = reference_lang(langs, preferred)
    ref_math = math_segments(texts[ref])
    ref_numbers = numbers_in(texts[ref])
    for lang, value in texts.items():
        math = math_segments(value)
        if math is None:
            report.error(where, f"{field}.{lang}: unbalanced $ (inline math must be $...$)")
            continue
        if lang == ref or ref_math is None:
            continue
        for problem in prose_problems(texts[ref], value):
            report.error(where, f"{field}.{lang}: {problem} (compared with {ref})")
        if Counter(math) != Counter(ref_math):
            missing = list((Counter(ref_math) - Counter(math)).elements())
            extra = list((Counter(math) - Counter(ref_math)).elements())
            report.error(
                where, f"{field}.{lang}: math differs from {ref} (missing {missing}, extra {extra})"
            )
        numbers = numbers_in(value)
        if numbers != ref_numbers:
            report.error(
                where,
                f"{field}.{lang}: numbers {_fmt(numbers)} differ from {ref} {_fmt(ref_numbers)}",
            )


def check_translations(
    report: Report,
    where: str,
    field: str,
    texts: dict[str, str],
    key_terms: list[dict] | None = None,
    answer: str | None = None,
) -> None:
    """The shared translation checks for every non-English version of an English text."""
    source = texts.get("en")
    if source is None:
        return
    source_terms = {t["id"]: t["text"]["en"] for t in key_terms or [] if "en" in t["text"]}
    for lang, value in texts.items():
        if lang == "en":
            continue
        terms = {t["id"]: t["text"][lang] for t in key_terms or [] if lang in t["text"]}
        for problem in translation_problems(
            source, source_terms, lang, value, list(terms), terms, answer=answer
        ):
            report.error(where, f"{field}.{lang}: {problem}")


# --------------------------------------------------------------------------- answers


def check_answer(report: Report, where: str, answer: str, answer_type: str) -> Fraction | None:
    value = parse_answer(answer)
    if value is None:
        report.error(where, f"answer {answer!r} can't be parsed")
        return None
    s = normalize(answer)
    if answer_type == "integer":
        if value.denominator != 1 or "/" in s or "." in s:
            report.error(where, f"answer {answer!r} is not an integer (answer_type integer)")
    elif answer_type == "decimal":
        if "." not in s or "/" in s:
            report.error(
                where, f"answer {answer!r} is not written as a decimal (answer_type decimal)"
            )
    elif answer_type == "fraction":
        if "/" not in s:
            report.error(
                where, f"answer {answer!r} is not written as a fraction (answer_type fraction)"
            )
        elif value.denominator == 1:
            report.error(where, f"answer {answer!r} is a whole number; use answer_type integer")
        else:
            canonical = f"{value.numerator}/{value.denominator}"
            if s.lstrip("+") != canonical:
                report.error(
                    where, f"answer {answer!r} should be written in lowest terms as {canonical!r}"
                )
    return value


def check_mistakes(report: Report, where: str, mistakes: list[dict], correct: Fraction | None):
    seen: set[Fraction] = set()
    for m in mistakes:
        value = parse_answer(m["answer"])
        if value is None:
            report.error(where, f"mistake answer {m['answer']!r} can't be parsed")
            continue
        if correct is not None and value == correct:
            report.error(where, f"mistake answer {m['answer']!r} equals the correct answer")
        if value in seen:
            report.error(where, f"mistake answer {m['answer']!r} is listed twice")
        seen.add(value)


# --------------------------------------------------------------------------- key terms


def check_key_terms(
    report: Report, where: str, item: dict, global_terms: dict[str, dict[str, tuple[str, str]]]
) -> None:
    text_langs = set(item["text"])
    ids_seen: set[str] = set()
    for term in item.get("key_terms", []):
        tid = term["id"]
        if tid in ids_seen:
            report.error(where, f"key term {tid!r} is listed twice")
        ids_seen.add(tid)
        missing = sorted(text_langs - set(term["text"]))
        if missing:
            report.error(where, f"key term {tid!r} has no text in {missing}")
        for lang, value in term["text"].items():
            known = global_terms.setdefault(tid, {}).get(lang)
            if known is None:
                global_terms[tid][lang] = (value, where)
            elif known[0] != value:
                report.error(
                    where,
                    f"key term {tid!r}.{lang} is {value!r} here but {known[0]!r} in {known[1]}",
                )


def check_source_status(report: Report, where: str, item: dict) -> None:
    """v2: the English text is the cited source, written by its authors (status human)."""
    status = item.get("translation_status", {}).get("en")
    if status != "human":
        report.error(where, f"translation_status.en is {status!r}; v2 source text is 'human'")


def check_status(report: Report, where: str, item: dict) -> None:
    status = item.get("translation_status")
    if status is None:
        return
    if set(status) != set(item["text"]):
        report.error(
            where,
            f"translation_status languages {sorted(status)} don't match "
            f"text languages {sorted(item['text'])}",
        )


# --------------------------------------------------------------------------- graph


def find_cycle(prereqs: dict[str, list[str]]) -> list[str] | None:
    WHITE, GREY, BLACK = 0, 1, 2
    colour = dict.fromkeys(prereqs, WHITE)
    stack: list[str] = []

    def visit(node: str) -> list[str] | None:
        colour[node] = GREY
        stack.append(node)
        for nxt in prereqs.get(node, []):
            if nxt not in colour:
                continue  # unknown prereq, reported elsewhere
            if colour[nxt] == GREY:
                return stack[stack.index(nxt) :] + [nxt]
            if colour[nxt] == WHITE and (cycle := visit(nxt)):
                return cycle
        stack.pop()
        colour[node] = BLACK
        return None

    for node in prereqs:
        if colour[node] == WHITE and (cycle := visit(node)):
            return cycle
    return None


def closure(concept: str, prereqs: dict[str, list[str]]) -> set[str]:
    seen: set[str] = set()
    todo = [concept]
    while todo:
        c = todo.pop()
        if c in seen or c not in prereqs:
            continue
        seen.add(c)
        todo.extend(prereqs[c])
    return seen


# --------------------------------------------------------------------------- sources


def is_v2(data: dict) -> bool:
    return str(data.get("version", "")).startswith("2")


def license_problem(license_: str) -> str | None:
    """Why a licence string is not allowed (None = allowed)."""
    value = " ".join(str(license_).split())
    if _FORBIDDEN_LICENSE.search(value):
        return f"licence {license_!r} is non-commercial or no-derivatives (not allowed)"
    if value not in ALLOWED_LICENSES:
        return f"licence {license_!r} is not one of {sorted(ALLOWED_LICENSES)}"
    return None


def check_source(report: Report, where: str, item: dict, *, required: bool) -> None:
    source = item.get("source")
    if source is None:
        if required:
            report.error(where, "no source (v2 content needs a cited, openly licensed source)")
        return
    if source.get("adapted") is True and not str(source.get("note", "")).strip():
        report.error(where, "source is adapted but has no note saying how")
    if not str(source.get("name", "")).strip():
        report.error(where, "source has no name")
    if not _URL.match(str(source.get("url", ""))):
        report.error(where, f"source url {source.get('url')!r} is not an https URL")
    if problem := license_problem(source.get("license", "")):
        report.error(where, f"source {problem}")
    if _BANNED_SOURCE.search(f"{source.get('url', '')} {source.get('name', '')}"):
        report.error(where, f"source {source.get('name')!r} is on the banned list (contract 2)")


def check_v2_ids(report: Report, data: dict) -> None:
    """v2 ids: concept = ccss_ + its standard code; question = <concept>_<n>."""
    for c in data["concepts"]:
        code = str(c.get("source", {}).get("code", "")).strip()
        if not code:
            report.error(f"concept {c['id']}", "source has no standard code")
        elif c["id"] != ccss_id(code):
            report.error(
                f"concept {c['id']}", f"id should be {ccss_id(code)!r} for standard {code}"
            )
        if "statement" not in c:
            report.error(f"concept {c['id']}", "no statement (the official standard text)")
        source = c.get("source", {})
        if not str(source.get("statement", "")).strip():
            report.error(f"concept {c['id']}", "source has no statement (the standard's text)")
        if source.get("adapted") is not False:
            report.error(
                f"concept {c['id']}", "source.adapted must be false (the graph as published)"
            )
        check_v2_status(report, f"concept {c['id']}", c)
    for q in data["questions"]:
        if not re.fullmatch(re.escape(q["concept"]) + r"_[1-9][0-9]*", q["id"]):
            report.error(f"question {q['id']}", f"id must be {q['concept']}_<n>")


def check_v2_status(report: Report, where: str, item: dict) -> None:
    """v2 concepts and topics need a translation_status, with en == "human"."""
    if "translation_status" not in item:
        report.error(where, "no translation_status (v2 needs one, with en: human)")
    else:
        check_source_status(report, where, item)


def check_topics(report: Report, data: dict, v2: bool) -> None:
    entries = {e["id"] for e in data["entries"]}
    seen = Counter(t["entry_id"] for t in data.get("topics", []))
    for t in data.get("topics", []):
        where = f"topic {t['entry_id']}"
        if t["entry_id"] not in entries:
            report.error(where, f"unknown entry {t['entry_id']!r}")
        if seen[t["entry_id"]] > 1:
            report.error(where, "more than one topic for this entry")
        if missing := sorted(set(t["title"]) - set(t["aliases"])):
            report.error(where, f"aliases missing for title languages {missing}")
        if extra := sorted(set(t["aliases"]) - set(t["title"])):
            report.error(where, f"aliases in languages without a title {extra}")
        status = t.get("translation_status")
        if status is not None and set(status) != set(t["title"]):
            report.error(where, "translation_status languages don't match title languages")
        check_translations(report, where, "title", t["title"])
        if v2:
            check_v2_status(report, where, t)
    if v2:
        for eid in sorted(entries - set(seen)):
            report.error(f"entry {eid}", "no topic (v2 lists every covered topic in `topics`)")


# --------------------------------------------------------------------------- main checks


def referential_checks(data: dict) -> Report:
    report = Report()
    concepts = {c["id"]: c for c in data["concepts"]}
    prereqs = {c["id"]: c["prereqs"] for c in data["concepts"]}

    # unique ids
    for cid, n in Counter(c["id"] for c in data["concepts"]).items():
        if n > 1:
            report.error(f"concept {cid}", f"concept id used {n} times")
    item_ids = [q["id"] for q in data["questions"]] + [e["id"] for e in data["entries"]]
    for iid, n in Counter(item_ids).items():
        if n > 1:
            report.error(iid, f"id used {n} times across questions and entries")
    for rc, n in Counter(r["concept"] for r in data["repairs"]).items():
        if n > 1:
            report.error(f"repair {rc}", f"{n} repairs for the same concept")

    # graph
    for cid, c in concepts.items():
        where = f"concept {cid}"
        for p in c["prereqs"]:
            if p == cid:
                report.error(where, "is its own prerequisite")
            elif p not in concepts:
                report.error(where, f"unknown prereq {p!r}")
            elif concepts[p]["layer"] >= c["layer"]:
                report.error(
                    where,
                    f"layer {c['layer']} must be higher than prereq {p!r} "
                    f"(layer {concepts[p]['layer']})",
                )
    cycle = find_cycle(prereqs)
    if cycle:
        report.error("concepts", "prerequisite cycle: " + " -> ".join(cycle))

    # concept names, statements and their translation status
    for c in data["concepts"]:
        where = f"concept {c['id']}"
        langs = set(c["name"])
        if "statement" in c:
            if set(c["statement"]) != langs:
                report.error(where, "statement and name have different languages")
            check_localized(report, where, "statement", c["statement"], preferred="en")
            check_translations(report, where, "statement", c["statement"])
            stated = c.get("source", {}).get("statement")
            if stated is not None and c["statement"]["en"] != stated:
                report.error(where, "statement.en differs from source.statement")
        check_translations(report, where, "name", c["name"])
        status = c.get("translation_status")
        if status is not None and set(status) != langs:
            report.error(where, "translation_status languages don't match name languages")

    # sources (required in v2)
    v2 = is_v2(data)
    for c in data["concepts"]:
        check_source(report, f"concept {c['id']}", c, required=v2)
    for q in data["questions"]:
        check_source(report, f"question {q['id']}", q, required=v2)
    for e in data["entries"]:
        check_source(report, f"entry {e['id']}", e, required=v2)
    if v2:
        check_v2_ids(report, data)
    check_topics(report, data, v2)
    # v2: English is the cited source text (status human) and the reference language
    ref_pref = "en" if v2 else None

    # questions
    questions = {q["id"]: q for q in data["questions"]}
    global_terms: dict[str, dict[str, tuple[str, str]]] = {}
    for q in data["questions"]:
        where = f"question {q['id']}"
        if q["concept"] not in concepts:
            report.error(where, f"unknown concept {q['concept']!r}")
        correct = check_answer(report, where, q["answer"], q["answer_type"])
        check_mistakes(report, where, q.get("mistakes", []), correct)
        check_status(report, where, q)
        check_key_terms(report, where, q, global_terms)
        check_localized(report, where, "text", q["text"], preferred=ref_pref)
        check_translations(report, where, "text", q["text"], q.get("key_terms"), q["answer"])
        if v2:
            check_source_status(report, where, q)

    # entries
    for e in data["entries"]:
        where = f"entry {e['id']}"
        if e["concept"] not in concepts:
            report.error(where, f"unknown concept {e['concept']!r}")
        if e["class_language"] not in e["text"]:
            report.error(where, f"no text in its class language {e['class_language']!r}")
        correct = None
        if v2 and "answer" not in e:
            report.error(where, "no answer (v2 entries need answer and answer_type)")
        if "answer" in e:
            correct = check_answer(report, where, e["answer"], e["answer_type"])
        if "attempt" in e:
            attempt = parse_answer(e["attempt"])
            if attempt is None:
                report.error(where, f"attempt {e['attempt']!r} can't be parsed")
            elif correct is not None and attempt == correct:
                report.error(where, f"attempt {e['attempt']!r} equals the correct answer")
        check_status(report, where, e)
        check_key_terms(report, where, e, global_terms)
        check_localized(report, where, "text", e["text"], preferred=ref_pref or e["class_language"])
        check_translations(report, where, "text", e["text"], e.get("key_terms"), e.get("answer"))
        if v2:
            check_source_status(report, where, e)

    # repairs
    for r in data["repairs"]:
        where = f"repair {r['concept']}"
        if r["concept"] not in concepts:
            report.error(where, f"unknown concept {r['concept']!r}")
        for i, step in enumerate(r["steps"], start=1):
            swhere = f"{where} step {i}"
            if set(step["title"]) != set(step["worked_example"]):
                report.error(swhere, "title and worked_example have different languages")
            for ex in step["exercises"]:
                if ex not in questions:
                    report.error(swhere, f"unknown exercise question {ex!r}")
            check_localized(report, swhere, "title", step["title"])
            check_localized(report, swhere, "worked_example", step["worked_example"])

    # v2: every concept needs at least 2 diagnosis questions (repair exercises don't count)
    if v2:
        exercises = {ex for r in data["repairs"] for s in r["steps"] for ex in s["exercises"]}
        per_concept = Counter(q["concept"] for q in data["questions"] if q["id"] not in exercises)
        for cid in concepts:
            if per_concept[cid] < MIN_QUESTIONS_PER_CONCEPT:
                report.error(
                    f"concept {cid}",
                    f"has {per_concept[cid]} question(s); v2 needs at least "
                    f"{MIN_QUESTIONS_PER_CONCEPT}",
                )
        # no orphans: every concept lies on some entry's route
        on_route = set().union(set(), *(closure(e["concept"], prereqs) for e in data["entries"]))
        for cid in concepts:
            if cid not in on_route:
                report.error(f"concept {cid}", "is not on any entry's route (orphan concept)")

    # coverage warnings (not errors): the engine can't test concepts without questions
    with_questions = {q["concept"] for q in data["questions"]}
    for e in data["entries"]:
        untested = sorted(closure(e["concept"], prereqs) - with_questions)
        if untested:
            report.warn(f"entry {e['id']}", f"concepts on its route without questions: {untested}")
    # any concept on an entry's route can be diagnosed as the root and then needs a repair path
    on_routes = set().union(*(closure(e["concept"], prereqs) for e in data["entries"]))
    repairless = sorted(on_routes - {r["concept"] for r in data["repairs"]})
    if repairless and not v2:  # v2 ships without repair paths (repairs: [])
        report.warn(
            "repairs",
            f"{len(repairless)} possible root concepts without a repair path: {repairless}",
        )

    return report


def validate(data: Any, schema: dict) -> Report:
    errors = schema_errors(data, schema)
    if errors:
        report = Report()
        report.errors = errors  # referential checks assume a schema-valid document
        return report
    return referential_checks(data)


DEFAULT_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "content" / "schema.json"


def validate_content(content: Any, schema: dict | None = None) -> list[str]:
    """Errors for a content dict (empty list = valid). Uses content/schema.json by default."""
    if schema is None:
        schema = json.loads(DEFAULT_SCHEMA_PATH.read_text(encoding="utf-8"))
    return validate(content, schema).errors


def summary(data: dict) -> str:
    return (
        f"{len(data['concepts'])} concepts, {len(data['questions'])} questions, "
        f"{len(data['entries'])} entries, {len(data['repairs'])} repairs"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Edurism content.json")
    parser.add_argument("content", type=Path)
    parser.add_argument(
        "--schema", type=Path, default=None, help="defaults to schema.json next to the content file"
    )
    args = parser.parse_args(argv)
    schema_path = args.schema or args.content.with_name("schema.json")

    try:
        data = json.loads(args.content.read_text(encoding="utf-8"))
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: can't load content or schema: {exc}", file=sys.stderr)
        return 1

    report = validate(data, schema)
    for w in report.warnings:
        print(f"warning: {w}")
    if report.errors:
        for e in report.errors:
            print(f"ERROR {e}", file=sys.stderr)
        print(f"FAILED: {len(report.errors)} error(s) in {args.content}", file=sys.stderr)
        return 1
    print(f"OK: {args.content} ({summary(data)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
