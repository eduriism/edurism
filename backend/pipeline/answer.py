"""Answer parser (docs/BUILD_PLAN.md 1.4). Mirrors frontend/src/lib/answer.ts.

parse_answer(text) -> exact reduced Fraction, or None if we couldn't read it
(the UI says "I couldn't read that", never "wrong").

Rules, in order:
1. remove all whitespace (incl. NBSP U+00A0, thin space U+2009, narrow NBSP U+202F, BOM U+FEFF);
2. map U+2212 (minus sign) and U+2013 (en dash) to "-";
3. map a decimal comma to a dot;
4. accept, with an optional leading + or -:
   integer "12", decimal "0.5" / ".5", or fraction "a/b" of unsigned integers with b != 0.
Only ASCII digits 0-9 are accepted, so Python and TypeScript behave the same.
"""

import re
from fractions import Fraction

_WHITESPACE = re.compile(r"[\s﻿]+")
_INTEGER_OR_DECIMAL = re.compile(r"^([+-]?)([0-9]+(?:\.[0-9]+)?|\.[0-9]+)$")
_FRACTION = re.compile(r"^([+-]?)([0-9]+)/([0-9]+)$")


def normalize(text: str) -> str:
    s = _WHITESPACE.sub("", text)
    s = s.replace("−", "-").replace("–", "-")
    return s.replace(",", ".")


def parse_answer(text: str) -> Fraction | None:
    if not isinstance(text, str):
        return None
    s = normalize(text)

    m = _FRACTION.match(s)
    if m:
        sign, num, den = m.groups()
        if int(den) == 0:
            return None
        value = Fraction(int(num), int(den))
        return -value if sign == "-" else value

    m = _INTEGER_OR_DECIMAL.match(s)
    if m:
        sign, number = m.groups()
        value = Fraction(number)  # exact: Fraction("0.1") == 1/10
        return -value if sign == "-" else value

    return None


def answers_equal(a: str, b: str) -> bool:
    """True if both parse and are the same number (0,5 == 0.5 == 1/2 == 2/4)."""
    fa, fb = parse_answer(a), parse_answer(b)
    return fa is not None and fb is not None and fa == fb
