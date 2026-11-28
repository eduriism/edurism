"""Checks for translated text. Standard library only, so they run inside the Lambda.

This is the one copy of these checks: the offline pipeline (`pipeline.validate`,
`pipeline.common`, `pipeline.translate_content`) imports them from here, and the live
`/translate` (app/live_translator.py) uses `translation_problems` directly. The shared cases in
tests/fixtures/translation_check_cases.json run against both callers.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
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
# ... and one shorter than MIN_LENGTH_RATIO times the source (minus slack) has dropped some.
# Chinese, Japanese, Korean and Cantonese need far fewer characters for the same sentence.
MIN_LENGTH_RATIO = 0.5
MIN_LENGTH_RATIO_DENSE = 0.35
DENSE_SCRIPT_LANGS = frozenset({"zh", "ja", "ko", "yue"})
# "Untranslated": more than this share of the source's prose words (4+ letters) copied verbatim.
# Only judged when the source has at least UNTRANSLATED_MIN_WORDS such words (names repeat).
UNTRANSLATED_SHARE = 0.6
UNTRANSLATED_MIN_WORDS = 5
# A language written in a non-Latin script must use it for at least this share of prose letters.
MIN_SCRIPT_SHARE = 0.5

# Base language -> Unicode script name prefix(es) (unicodedata.name) of its usual script. Only
# languages with one clear non-Latin script: ku (Latin or Arabic), sr (Cyrillic or Latin), ks
# and others with competing scripts are not checked.
SCRIPT_OF_LANG: dict[str, tuple[str, ...]] = {
    **dict.fromkeys(("ar", "fa", "ps", "ur", "ug", "sd", "ckb", "prs"), ("ARABIC",)),
    **dict.fromkeys(
        ("ru", "uk", "be", "bg", "mk", "kk", "ky", "mn", "tg", "tt", "ce"), ("CYRILLIC",)
    ),
    "el": ("GREEK",),
    **dict.fromkeys(("he", "yi"), ("HEBREW",)),
    **dict.fromkeys(("hi", "mr", "ne", "sa"), ("DEVANAGARI",)),
    **dict.fromkeys(("bn", "as"), ("BENGALI",)),
    "pa": ("GURMUKHI",),
    "gu": ("GUJARATI",),
    "or": ("ORIYA",),
    "ta": ("TAMIL",),
    "te": ("TELUGU",),
    "kn": ("KANNADA",),
    "ml": ("MALAYALAM",),
    "si": ("SINHALA",),
    "th": ("THAI",),
    "lo": ("LAO",),
    "km": ("KHMER",),
    "my": ("MYANMAR",),
    **dict.fromkeys(("bo", "dz"), ("TIBETAN",)),
    "ka": ("GEORGIAN",),
    "hy": ("ARMENIAN",),
    **dict.fromkeys(("am", "ti", "tig"), ("ETHIOPIC",)),
    **dict.fromkeys(("syr", "aii"), ("SYRIAC",)),
    **dict.fromkeys(("zh", "yue"), ("CJK",)),
    "ja": ("CJK", "HIRAGANA", "KATAKANA"),
    "ko": ("HANGUL", "CJK"),
}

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
# A unit abbreviation right after a number (5 cm, 2,5 kg, 3\,\text{m}, 4 m², 20 °C). Only after
# a number, so "m" in a word, French "l'aire" or a variable named g never count as units.
_UNIT_ABBR = re.compile(
    r"(?<![\w.,])\d+(?:[.,]\d+)?\s*(?:\\[,;! ]\s*|~\s*)?(?:\\(?:text|mathrm)\s*\{\s*)?"
    r"(?P<unit>km|cm|mm|mg|kg|ml|mL|ft|yd|mi|lb|lbs|oz|gal|m|g|l|L|°\s?[CF])"
    r"(?:²|³|\^\{?[23]\}?)?(?![^\W\d_])"
)
# English unit words in the source, so "5 meters" -> "5 m" in a translation is not an added unit.
_EN_UNIT_WORDS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pattern, re.I), unit)
    for pattern, unit in (
        (r"\bkilomet(?:er|re)s?\b", "km"),
        (r"\bcentimet(?:er|re)s?\b", "cm"),
        (r"\bmillimet(?:er|re)s?\b", "mm"),
        (r"\bmet(?:er|re)s?\b", "m"),
        (r"\bmilligrams?\b", "mg"),
        (r"\bkilograms?\b", "kg"),
        (r"\bgrams?\b", "g"),
        (r"\bmillilit(?:er|re)s?\b", "ml"),
        (r"\blit(?:er|re)s?\b", "l"),
        (r"\bcelsius\b", "°C"),
        (r"\bfahrenheit\b", "°F"),
        (r"\b(?:foot|feet)\b", "ft"),
        (r"\byards?\b", "yd"),
        (r"\bmiles?\b", "mi"),
        (r"\bpounds?\b", "lb"),
        (r"\bounces?\b", "oz"),
        (r"\bgallons?\b", "gal"),
    )
)
_UNIT_ALIAS = {"mL": "ml", "L": "l", "lbs": "lb"}
_MINUS = str.maketrans({"−": "-", "–": "-"})
_WORD = re.compile(r"\w+")
_PROSE_WORD = re.compile(r"[^\W\d_]{4,}")
_DIGITS = str.maketrans(
    {
        **{chr(0x0660 + i): str(i) for i in range(10)},  # Arabic-Indic ٠-٩
        **{chr(0x06F0 + i): str(i) for i in range(10)},  # Extended Arabic-Indic (Persian/Urdu) ۰-۹
        "٫": ".",  # Arabic decimal separator
    }
)


@dataclass(frozen=True)
class Problem:
    """One reason to reject a translation.

    `code` is a fixed category (safe to log: never any learner or model text), `message` the
    explanation sent back to the model on the retry (it may quote the text).
    Codes: latex, labels_untranslated, labels_merged, prose_latex, arrow, line_breaks,
    unit_converted, unit, numbers, math_numbers, key_term_ids, key_term:<id>, untranslated,
    script, answer_leak, too_long, too_short.
    """

    code: str
    message: str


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
    return [p.message for p in prose_issues(source_text, text)]


def prose_issues(source_text: str, text: str) -> list[Problem]:
    """`prose_problems` with category codes."""
    problems: list[Problem] = []
    src, out = prose_of(source_text), prose_of(text)
    if added := sorted(set(_COMMAND.findall(out)) - set(_COMMAND.findall(src))):
        problems.append(
            Problem(
                "prose_latex", f"LaTeX commands outside $...$ that the source doesn't have: {added}"
            )
        )
    if any(arrow in out and arrow not in src for arrow in ("->", "→")):
        problems.append(
            Problem("arrow", "an arrow (-> or →) outside $...$ that the source doesn't have")
        )
    if text.count("\n") > source_text.count("\n"):
        problems.append(Problem("line_breaks", "more line breaks than the source (an added note?)"))
    swapped = sorted({m.group(0).lower() for m in _METRIC_UNIT.finditer(out)})
    if swapped and _IMPERIAL_UNIT.search(src) and not _METRIC_UNIT.search(src):
        problems.append(
            Problem(
                "unit_converted",
                f"a unit was converted ({', '.join(swapped)}): keep the source's units "
                "(acre stays acre, mile stays mile)",
            )
        )
    elif added_units := sorted(units_in(text) - units_in(source_text, english=True)):
        problems.append(
            Problem(
                "unit",
                f"units {added_units} that the source doesn't have: keep the source's units",
            )
        )
    return problems


def units_in(text: str, *, english: bool = False) -> set[str]:
    """Unit abbreviations written after a number (5 cm, 2 kg, 20 °C), canonicalised.

    With `english`, English unit words (meters, pounds, ...) count too: the source is English.
    """
    found = {_UNIT_ALIAS.get(u, u) for u in (m["unit"] for m in _UNIT_ABBR.finditer(text))}
    found = {u.replace(" ", "") for u in found}
    if english:
        found |= {unit for pattern, unit in _EN_UNIT_WORDS if pattern.search(text)}
    return found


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
    words = _WORD.findall(s)
    term_words = _WORD.findall(t)
    if len(term_words) > 1:
        # Multi-word terms inflect word by word (ru "двусторонняя таблица" -> "в двусторонней
        # таблице", ro "tabel" -> "tabelul", ar prefixes "ال"): every word of the term must match
        # a word of the text, short words (e, cu, de) exactly, longer ones by their stem.
        return all(
            any(w == tw if len(w) <= 2 else w[: max(3, len(w) - 3)] in tw for tw in words)
            for w in term_words
        )
    # Short single words inflect at the end (ro "arie" -> "aria", ti "ርዝመት" -> "ርዝመቱ"): accept a
    # word of the text that shares all but the term's last letter (at least 3 letters).
    if len(t) >= 4 and not any(ch.isspace() for ch in t):
        head = t[:-1]
        return any(word.startswith(head) for word in words)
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


def _script_share(text: str, prefixes: tuple[str, ...]) -> float | None:
    """Share of the letters in `text` that belong to one of the scripts (None: no letters)."""
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return None
    hits = sum(1 for ch in letters if unicodedata.name(ch, "").startswith(prefixes))
    return hits / len(letters)


def _segment_numbers(text: str) -> Counter | None:
    r"""Per $...$ segment, the numbers in order (labels included); a multiset of those tuples."""
    segments = math_segments(text, mask_labels=False)
    if segments is None:
        return None
    return Counter(tuple(_VALIDATOR_NUMBER.findall(seg)) for seg in segments)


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
    return [
        p.message
        for p in translation_issues(
            source_text,
            source_terms,
            lang,
            text,
            term_ids,
            terms,
            source_lang=source_lang,
            answer=answer,
        )
    ]


def translation_issues(
    source_text: str,
    source_terms: Mapping[str, str],
    lang: str,
    text: str,
    term_ids: Sequence[str],
    terms: Mapping[str, str],
    *,
    source_lang: str = "en",
    answer: str | None = None,
) -> list[Problem]:
    """`translation_problems` as `Problem`s: the same messages, each with a loggable code."""
    problems: list[Problem] = []
    base = lang.split("-")[0].lower()
    translated = base != source_lang.split("-")[0].lower()
    src_math, math = math_segments(source_text), math_segments(text)
    if math is None:
        problems.append(Problem("latex", "unbalanced $ (inline math must be $...$)"))
    elif src_math is not None and Counter(math) != Counter(src_math):
        missing = list((Counter(src_math) - Counter(math)).elements())
        extra = list((Counter(math) - Counter(src_math)).elements())
        problems.append(
            Problem("latex", f"LaTeX differs from the source (missing {missing}, extra {extra})")
        )
    elif src_math is not None:
        worded = [w for w in text_labels(source_text) if is_worded_label(w)]
        out_worded = [w for w in text_labels(text) if is_worded_label(w)]
        if translated and worded and all(w in text_labels(text) for w in worded):
            # labels with words (e.g. table headings) must be translated: reject when all of
            # them were copied unchanged
            problems.append(
                Problem(
                    "labels_untranslated",
                    "the words inside the \\text{...} labels were not translated (translate "
                    "those words; keep the rest of $...$ unchanged)",
                )
            )
        elif len({w.casefold() for w in out_worded}) < len({w.casefold() for w in worded}):
            problems.append(
                Problem(
                    "labels_merged",
                    "two different \\text{...} labels got the same translation (each label "
                    "must stay distinct)",
                )
            )
        if _segment_numbers(text) != _segment_numbers(source_text):
            problems.append(
                Problem(
                    "math_numbers",
                    "the numbers inside a $...$ segment (its \\text{...} labels included) "
                    "differ from the source's, or are in another order",
                )
            )
    if math is not None:
        problems += prose_issues(source_text, text)

    src_numbers, numbers = numbers_in_text(source_text, source_lang), numbers_in_text(text, lang)
    if numbers != src_numbers:
        problems.append(
            Problem(
                "numbers", f"numbers {_fmt(numbers)} differ from the source {_fmt(src_numbers)}"
            )
        )
    elif numbers_in(text) != numbers_in(source_text):
        problems.append(
            Problem(
                "numbers",
                "numbers differ from the source under the content validator's rule "
                "(use the language's decimal separator, no thousands separators)",
            )
        )

    if len(term_ids) != len(set(term_ids)):
        problems.append(Problem("key_term_ids", "a key term id is listed twice"))
    if set(term_ids) != set(source_terms):
        problems.append(
            Problem(
                "key_term_ids",
                f"key term ids {sorted(set(term_ids))} differ from the source "
                f"{sorted(source_terms)}",
            )
        )
    for tid, word in terms.items():
        if tid in source_terms and not term_in_text(word, text):
            problems.append(
                Problem(
                    f"key_term:{tid}",
                    f"key term {tid!r} ({word!r}) does not occur in the text: use it in the "
                    "text, or return the key term exactly as written in your text",
                )
            )

    if translated:
        problems += _untranslated(source_text, text, base)

    if answer is not None:
        leaked = _squash(answer)
        if len(leaked) >= 2 and leaked in _squash(text) and leaked not in _squash(source_text):
            problems.append(
                Problem("answer_leak", "the translation contains the answer, the source doesn't")
            )
    if len(text) > MAX_LENGTH_RATIO * len(source_text) + LENGTH_SLACK:
        problems.append(
            Problem("too_long", "translation is much longer than the source (added content?)")
        )
    ratio = MIN_LENGTH_RATIO_DENSE if base in DENSE_SCRIPT_LANGS else MIN_LENGTH_RATIO
    if len(text) < ratio * len(source_text) - 20:
        problems.append(
            Problem("too_short", "translation is much shorter than the source (dropped content?)")
        )
    return problems


def _untranslated(source_text: str, text: str, base: str) -> list[Problem]:
    """The text left (mostly) in the source language, or not written in the language's script."""
    src_prose, out_prose = prose_of(source_text), prose_of(text)
    if text == source_text and re.search(r"[A-Za-z]{3}", src_prose):
        return [Problem("untranslated", "text was not translated")]
    src_words = {w.casefold() for w in _PROSE_WORD.findall(src_prose)}
    if len(src_words) >= UNTRANSLATED_MIN_WORDS:
        out_words = {w.casefold() for w in _WORD.findall(out_prose)}
        copied = len(src_words & out_words) / len(src_words)
        if copied > UNTRANSLATED_SHARE:
            return [
                Problem(
                    "untranslated",
                    f"text was not translated ({round(copied * 100)}% of the source's words "
                    "are left as they are)",
                )
            ]
    script = SCRIPT_OF_LANG.get(base)
    if script is not None:
        share = _script_share(out_prose, script)
        if share is not None and share < MIN_SCRIPT_SHARE:
            return [
                Problem(
                    "script",
                    f"most of the text is not written in the usual script of {base} "
                    f"({round(share * 100)}% of the letters are)",
                )
            ]
    return []
