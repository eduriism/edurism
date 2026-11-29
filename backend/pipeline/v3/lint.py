"""Code checks for bank questions (shared by generation, import and validation).

A question that fails any check never enters content/bank/. The rules make questions short,
text-only and unambiguous, so they work on a phone and through machine translation.
"""

from __future__ import annotations

import re
from fractions import Fraction

from app.text_checks import term_in_text
from pipeline.answer import parse_answer

#: Longest question text (characters, after the numbers are filled in), per level.
MAX_CHARS = {"school": 240, "high_school": 280, "university": 300}
MAX_SENTENCES = 4
MAX_KEY_TERMS = 3
MAX_NUMERATOR = 1_000_000
MAX_DENOMINATOR = 1000

# Anything that needs a picture, a table or a layout the text doesn't carry.
VISUAL = re.compile(
    r"\b(figure|diagram|picture|pictured|image|illustration|shown|shows below|below|above|"
    r"sketch|draw an?|draw the|drawing of|look at|shaded|colou?red|"
    r"(?:the|this|following|two-way|frequency) table|grid paper|number line shown|"
    r"tape diagram|graph paper|applet|on the left|on the right)\b",
    re.IGNORECASE,
)
# Drafting left in the text: the model correcting itself mid-question.
DRAFTING = re.compile(
    r"\b(is not used|not used here|instead,|actually|wait|let me|oops|correction|scratch that|"
    r"ignore (?:this|that|the)|typo|rather,|I mean|on second thought)\b",
    re.IGNORECASE,
)
KEY_TERM_ID = re.compile(r"^[a-z][a-z0-9_]*$")
_SENTENCE_END = re.compile(r"[.?!](?:\s|$)")
_MATH = re.compile(r"\$[^$]*\$")
# The answer-format sentence the pipeline adds; it doesn't count as a sentence of the problem.
_FORMAT_NOTE = re.compile(r"\s*Give the answer as a fraction\.")


def answer_string(value: Fraction) -> tuple[str, str]:
    """Canonical answer text and answer_type for an exact value."""
    if value.denominator == 1:
        return str(value.numerator), "integer"
    den = value.denominator
    while den % 2 == 0:
        den //= 2
    while den % 5 == 0:
        den //= 5
    if den == 1 and value.denominator <= 1000:
        # terminating decimal, written exactly
        digits = 0
        scaled = value
        while scaled.denominator != 1:
            scaled *= 10
            digits += 1
        sign = "-" if scaled < 0 else ""
        n = str(abs(scaled.numerator)).rjust(digits + 1, "0")
        return f"{sign}{n[:-digits]}.{n[-digits:]}", "decimal"
    return f"{value.numerator}/{value.denominator}", "fraction"


def _unescaped_dollars(text: str) -> int:
    return len(re.findall(r"(?<!\\)\$", text))


def lint_question(q: dict, level: str) -> list[str]:
    """Reasons to reject an English bank question (empty list = accepted)."""
    problems: list[str] = []
    text = q.get("text", {}).get("en", "")
    if not isinstance(text, str) or not text.strip():
        return ["empty text"]
    if "\n" in text.strip():
        problems.append("more than one line")
    limit = MAX_CHARS.get(level, MAX_CHARS["school"])
    if len(text) > limit:
        problems.append(f"too long ({len(text)} > {limit} characters)")
    if _unescaped_dollars(text) % 2:
        problems.append("unbalanced $ maths")
    prose = _MATH.sub(" ", _FORMAT_NOTE.sub("", text))
    hit = VISUAL.search(prose)
    if hit:
        problems.append(f"refers to something visual ({hit.group(0)!r})")
    drafting = DRAFTING.search(prose)
    if drafting:
        problems.append(f"drafting left in the text ({drafting.group(0)!r})")
    if len(_SENTENCE_END.findall(prose.strip() + " ")) > MAX_SENTENCES:
        problems.append(f"more than {MAX_SENTENCES} sentences")
    if "{" in prose or "}" in prose:
        problems.append("placeholder left in the text")
    answer = q.get("answer", "")
    value = parse_answer(answer)
    if value is None:
        problems.append(f"answer {answer!r} is not readable")
    else:
        if abs(value.numerator) > MAX_NUMERATOR or value.denominator > MAX_DENOMINATOR:
            problems.append(f"answer {answer!r} is too large")
        canonical_type = answer_string(value)[1]
        declared = q.get("answer_type")
        if declared not in ("integer", "decimal", "fraction"):
            problems.append(f"unknown answer_type {declared!r}")
        elif (declared == "integer") != (canonical_type == "integer") or (
            canonical_type == "fraction" and declared != "fraction"
        ):
            problems.append(f"answer {answer!r} does not fit answer_type {declared!r}")
        if (
            value != 0
            and answer.lstrip("-") in re.findall(r"\d+(?:\.\d+)?", text)
            and len(answer.lstrip("-")) > 1
            and _answer_is_given(text, answer)
        ):
            problems.append("the text gives the answer away")
    terms = q.get("key_terms") or []
    if len(terms) > MAX_KEY_TERMS:
        problems.append("more than 3 key terms")
    for term in terms:
        tid, ttext = term.get("id", ""), term.get("text", {}).get("en", "")
        if not KEY_TERM_ID.match(tid):
            problems.append(f"key term id {tid!r} is not snake_case")
        elif not term_in_text(ttext, text):
            problems.append(f"key term {ttext!r} is not in the text")
    return problems


def _answer_is_given(text: str, answer: str) -> bool:
    """`= answer` or `is answer.` at the very end of the text gives it away."""
    a = re.escape(answer)
    return re.search(rf"(=\s*{a}\s*\$?\s*[.?]?\s*$)", text) is not None
