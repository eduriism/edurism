"""Answer parser (docs/BUILD_PLAN.md 1.4). Mirrors frontend/src/lib/answer.ts exactly.

parse_answer(text) -> exact reduced Fraction, or None if we couldn't read it
(the UI says "I couldn't read that", never "wrong").

Rules, in order:
1. a mixed number ("1 1/2", "-2 3/4") is unreadable: removing the space would read it as 11/2;
2. remove all whitespace, the explicit WHITESPACE class below (the same in TypeScript; Python's
   and JavaScript's own classes differ, e.g. U+001C and U+0085 are not whitespace here);
3. map U+2212 (minus sign) and U+2013 (en dash) to "-";
4. map a decimal comma to a dot;
5. an ambiguous thousands separator ("1,200", "1.200", "12.500") is unreadable: 1-3 digits not
   starting with 0, then groups of exactly 3 ("0,125" is still 1/8, "1 200" is still 1200);
6. accept, with an optional leading + or -:
   integer "12", decimal "0.5" / ".5", or fraction "a/b" of unsigned integers with b != 0.
Only ASCII digits 0-9 are accepted, so Python and TypeScript behave the same.
"""

import re
from fractions import Fraction

# tab, LF, VT, FF, CR, space, NBSP, ogham space, U+2000-U+200B (en quad ... zero-width space),
# line/paragraph separator, narrow NBSP, medium math space, ideographic space, BOM.
WHITESPACE = "\t\n\x0b\x0c\r \u00a0\u1680\u2000-\u200b\u2028\u2029\u202f\u205f\u3000\ufeff"
_WHITESPACE = re.compile(f"[{WHITESPACE}]+")
_MIXED_NUMBER = re.compile(
    f"^[{WHITESPACE}]*[+\\-\u2212\u2013]?[{WHITESPACE}]*[0-9]+[{WHITESPACE}]+[0-9]+"
    f"[{WHITESPACE}]*/[{WHITESPACE}]*[0-9]+[{WHITESPACE}]*$"
)
_THOUSANDS = re.compile(r"^[+-]?[1-9][0-9]{0,2}(?:[.,][0-9]{3})+$")
_INTEGER_OR_DECIMAL = re.compile(r"^([+-]?)([0-9]+(?:\.[0-9]+)?|\.[0-9]+)$")
_FRACTION = re.compile(r"^([+-]?)([0-9]+)/([0-9]+)$")


def normalize(text: str) -> str:
    s = _WHITESPACE.sub("", text)
    s = s.replace("\u2212", "-").replace("\u2013", "-")
    return s.replace(",", ".")


def parse_answer(text: str) -> Fraction | None:
    if not isinstance(text, str):
        return None
    if _MIXED_NUMBER.match(text):
        return None
    s = normalize(text)
    if _THOUSANDS.match(s):
        return None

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
