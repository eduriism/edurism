"""Checks for translated text. Standard library only, so they run inside the Lambda.

This is the one copy of these checks: the offline pipeline (`pipeline.validate`,
`pipeline.common`, `pipeline.translate_content`) imports them from here, and the live
`/translate` (app/live_translator.py) uses `translation_problems` directly. The shared cases in
tests/fixtures/translation_check_cases.json run against both callers.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from fractions import Fraction

# Languages that write decimals with a comma in running text (base subtag).
DECIMAL_COMMA_LANGS = frozenset({
    "az", "be", "bg", "bs", "ca", "cs", "da", "de", "el", "es", "et", "eu", "fi", "fr", "gl",
    "hr", "hu", "id", "is", "it", "ka", "kk", "ky", "lt", "lv", "mk", "mn", "nb", "nl", "nn",
    "no", "pl", "pt", "ro", "ru", "sk", "sl", "sq", "sr", "sv", "tr", "uk", "uz", "vi",
})  # fmt: skip

# A translation longer than this many times the source (plus slack) has added content.
MAX_LENGTH_RATIO = 3
LENGTH_SLACK = 40

_VALIDATOR_NUMBER = re.compile(r"(?<![0-9])[0-9]+(?:[.,][0-9]+)?")
_MATH = re.compile(r"\$([^$]*)\$")
_TEXT_LABEL = re.compile(r"(\\text\s*)\{[^{}]*\}")
_LABEL = re.compile(r"\\text\s*\{([^{}]*)\}")
# A worded label: a run of 3+ letters, or any non-Latin letter (short CJK words). Labels without
# one (\text{2016}, \text{A | B}) are data and must stay verbatim.
_LABEL_WORD = re.compile(r"[^\W\d_]{3}|[^\W\d_A-Za-z]")
_COMMAND = re.compile(r"\\[A-Za-z]+")
# Metric area/length units a model may swap in for an imperial one (not "kilo": Turkish
# "kilo almak" means to gain weight).
_METRIC_UNIT = re.compile(r"dekar|dönüm|hektar|hect[aá]re|hectárea|kilomet|kilómet", re.I)
_IMPERIAL_UNIT = re.compile(
    r"\b(?:acre|mile|pound|foot|feet|inch|inches|yard|gallon|pint|ounce|bushel)s?\b", re.I
)
_MINUS = str.maketrans({"−": "-", "–": "-"})
_WORD = re.compile(r"\w+")
_DIGITS = str.maketrans(
    {
        **{chr(0x0660 + i): str(i) for i in range(10)},  # Arabic-Indic ٠-٩
        **{chr(0x06F0 + i): str(i) for i in range(10)},  # Extended Arabic-Indic (Persian/Urdu) ۰-۹
        "٫": ".",  # Arabic decimal separator
    }
)


def decimal_separator(lang: str) -> str:
    return "," if lang.split("-")[0].lower() in DECIMAL_COMMA_LANGS else "."


def mask_text_labels(segment: str) -> str:
    r"""`\text{apple}` -> `\text{}`: worded \text{...} labels are translated, so only the rest
    of the LaTeX has to match. Labels without words (\text{2016}, \text{A | B}) are not masked:
    they must stay verbatim and in place. Numbers anywhere in the text, labels included, are
    still compared separately."""

    def mask(m: re.Match[str]) -> str:
        label = m.group(0)[len(m.group(1)) :]
        return m.group(1) + "{}" if _LABEL_WORD.search(label) else m.group(0)

    return _TEXT_LABEL.sub(mask, segment)


def prose_of(text: str) -> str:
    """The text outside $...$ (inline math replaced by a space, \\$ currency signs dropped)."""
    return _MATH.sub(" ", text.replace("\\$", ""))


def prose_problems(source_text: str, text: str) -> list[str]:
    """What a translation must not add outside $...$: LaTeX commands, arrows, line breaks.

    Catches translator notes such as "Note: the \\text{...} labels were translated: a -> b".
    """
    problems = []
    src, out = prose_of(source_text), prose_of(text)
    if added := sorted(set(_COMMAND.findall(out)) - set(_COMMAND.findall(src))):
        problems.append(f"LaTeX commands outside $...$ that the source doesn't have: {added}")
    if any(arrow in out and arrow not in src for arrow in ("->", "→")):
        problems.append("an arrow (-> or →) outside $...$ that the source doesn't have")
    if text.count("\n") > source_text.count("\n"):
        problems.append("more line breaks than the source (an added note?)")
    swapped = sorted({m.group(0).lower() for m in _METRIC_UNIT.finditer(out)})
    if swapped and _IMPERIAL_UNIT.search(src) and not _METRIC_UNIT.search(src):
        problems.append(
            f"a unit was converted ({', '.join(swapped)}): keep the source's units "
            "(acre stays acre, mile stays mile)"
        )
    return problems


def math_segments(text: str, *, mask_labels: bool = True) -> list[str] | None:
    r"""Return the $...$ segments (whitespace-normalised), or None if the $ are unbalanced.

    With `mask_labels` (the default, used by every comparison) the contents of \text{...}
    labels are blanked, so a translated table label still counts as the same math."""
    stripped = text.replace("\\$", "")
    if stripped.count("$") % 2:
        return None
    segments = [" ".join(m.split()) for m in _MATH.findall(stripped)]
    return [mask_text_labels(s) for s in segments] if mask_labels else segments


def is_worded_label(label: str) -> bool:
    """A label with words (translated), as opposed to data like 2016 or A | B (verbatim)."""
    return _LABEL_WORD.search(label) is not None


def text_labels(text: str) -> list[str]:
    r"""The contents of the \text{...} labels inside $...$, in order."""
    stripped = text.replace("\\$", "")
    return [m.group(1).strip() for seg in _MATH.findall(stripped) for m in _LABEL.finditer(seg)]


def prompt_notes(source_text: str) -> str:
    """Extra prompt rules for what a text contains (sent in the prompt's feedback slot)."""
    notes = []
    if _TEXT_LABEL.search(source_text):
        notes.append(
            "Exception to the $...$ rule: the words inside each \\text{...} label are part of "
            "the question (for example table headings like \\text{warmed up}) and MUST be "
            "translated (in German, \\text{warmed up} becomes \\text{aufgewärmt}). Labels "
            "without words, such as \\text{2016} or \\text{A | B}, stay exactly as they are. "
            "Keep everything else in $...$ exactly as it is, character for character, including "
            "the numbers. Return only the translated question, with no notes or comments."
        )
    if "\\$" in source_text:
        notes.append(
            "\\$ is a currency sign, not math: keep \\$, and write the amount after it like any "
            "other number outside $...$, with the target language's decimal separator "
            "(\\$12.00 becomes \\$12,00 in German, Turkish and Spanish)."
        )
    if _IMPERIAL_UNIT.search(source_text):
        notes.append(
            "Keep every unit of measurement as it is in the source and translate only its name "
            "(acre stays an acre: Acre in German, akre in Turkish, acre in Spanish; a pound "
            "stays a pound). Never swap in another unit such as a kilo, dekar or hectare."
        )
    return "".join(f"\nNote: {n}\n" for n in notes)


def numbers_in(text: str) -> Counter:
    """The content validator's number rule: digits with an optional `.` or `,` decimal part."""
    return Counter(Fraction(n.replace(",", ".")) for n in _VALIDATOR_NUMBER.findall(text))


def _number_pattern(sep: str) -> re.Pattern[str]:
    # optional unary minus (not after a digit, letter, ')' '}' or ']'), then ASCII digits with an
    # optional decimal part. Non-ASCII digits are not numbers, so they never match the source.
    return re.compile(
        r"(?P<sign>(?<![0-9A-Za-z)}\]])-)?(?<![0-9])(?P<int>[0-9]+)(?:"
        + re.escape(sep)
        + r"(?P<frac>[0-9]+))?"
    )


def numbers_in_text(text: str, lang: str) -> Counter:
    """Multiset of the numbers in a text, read the way a reader of `lang` reads them.

    Prose uses the language's decimal separator; inside $...$ LaTeX a dot (or {,}) is decimal.
    "0,5" (de) and "0.5" (en) are both 1/2; "−3" and "-3" are both -3; $\\frac{1}{2}$ is 1 and 2.
    """
    s = text.replace("\\$", "").translate(_MINUS)
    parts = s.split("$")
    out: Counter = Counter()
    for i, part in enumerate(parts):
        if i % 2:  # inside $...$
            part, sep = part.replace("{,}", "."), "."
        else:
            sep = decimal_separator(lang)
        for m in _number_pattern(sep).finditer(part):
            value = Fraction(m["int"] + ("." + m["frac"] if m["frac"] else ""))
            out[-value if m["sign"] else value] += 1
    return out


def term_in_text(term: str, text: str) -> bool:
    """Lenient presence check: the term's stem (allowing inflection endings) appears in the text."""
    t, s = term.casefold().strip(), text.casefold()
    if not t:
        return False
    if t in s:
        return True
    stem = t[: max(4, len(t) - 3)]
    if len(stem) >= 4 and stem in s:
        return True
    # Short single words inflect at the end (ro "arie" -> "aria", ti "ርዝመት" -> "ርዝመቱ"): accept a
    # word of the text that shares all but the term's last letter (at least 3 letters).
    if len(t) >= 4 and not any(ch.isspace() for ch in t):
        head = t[:-1]
        return any(word.startswith(head) for word in _WORD.findall(s))
    return False


def normalize_digits(text: str) -> str:
    """Arabic-Indic and Persian digits (and the Arabic decimal separator) to ASCII.

    Models sometimes write ۳ or ٣ despite the "digits 0-9" rule; the number checks then compare
    the same values, and the stored text uses the same digits as the math and the answer input.
    """
    return text.translate(_DIGITS)


def _fmt(counter: Counter) -> str:
    return "[" + ", ".join(str(x) for x in sorted(counter.elements())) + "]"


def _squash(text: str) -> str:
    return "".join(text.translate(_MINUS).split()).casefold()


def translation_problems(
    source_text: str,
    source_terms: Mapping[str, str],
    lang: str,
    text: str,
    term_ids: Sequence[str],
    terms: Mapping[str, str],
    *,
    source_lang: str = "en",
    answer: str | None = None,
) -> list[str]:
    """Reasons to reject a translation of `source_text` into `lang` (empty list = accepted).

    `source_terms`: key-term id -> source word. `term_ids`: the ids exactly as the model returned
    them (duplicates matter). `terms`: id -> translated word. `answer`: the item's answer; it must
    not appear in the translation unless it is already in the source.
    """
    problems: list[str] = []
    src_math, math = math_segments(source_text), math_segments(text)
    if math is None:
        problems.append("unbalanced $ (inline math must be $...$)")
    elif src_math is not None and Counter(math) != Counter(src_math):
        missing = list((Counter(src_math) - Counter(math)).elements())
        extra = list((Counter(math) - Counter(src_math)).elements())
        problems.append(f"LaTeX differs from the source (missing {missing}, extra {extra})")
    elif lang.split("-")[0] != source_lang.split("-")[0]:
        # labels with words (e.g. table headings) must be translated: reject when all of them
        # were copied unchanged
        worded = [w for w in text_labels(source_text) if is_worded_label(w)]
        if worded and all(w in text_labels(text) for w in worded):
            problems.append(
                "the words inside the \\text{...} labels were not translated (translate those "
                "words; keep the rest of $...$ unchanged)"
            )
    if math is not None:
        problems += prose_problems(source_text, text)

    src_numbers, numbers = numbers_in_text(source_text, source_lang), numbers_in_text(text, lang)
    if numbers != src_numbers:
        problems.append(f"numbers {_fmt(numbers)} differ from the source {_fmt(src_numbers)}")
    elif numbers_in(text) != numbers_in(source_text):
        problems.append(
            "numbers differ from the source under the content validator's rule "
            "(use the language's decimal separator, no thousands separators)"
        )

    if len(term_ids) != len(set(term_ids)):
        problems.append("a key term id is listed twice")
    if set(term_ids) != set(source_terms):
        problems.append(
            f"key term ids {sorted(set(term_ids))} differ from the source {sorted(source_terms)}"
        )
    for tid, word in terms.items():
        if tid in source_terms and not term_in_text(word, text):
            problems.append(f"key term {tid!r} ({word!r}) does not occur in the text")

    if text == source_text and re.search(r"[A-Za-z]{3}", re.sub(r"\$[^$]*\$", "", text)):
        problems.append("text was not translated")

    if answer is not None:
        leaked = _squash(answer)
        if len(leaked) >= 2 and leaked in _squash(text) and leaked not in _squash(source_text):
            problems.append("the translation contains the answer, the source doesn't")
    if len(text) > MAX_LENGTH_RATIO * len(source_text) + LENGTH_SLACK:
        problems.append("translation is much longer than the source (added content?)")
    return problems
