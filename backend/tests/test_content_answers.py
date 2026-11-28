"""Independent sympy check of every hand-written answer in content/content.json.

Each stored answer must equal the sympy computation below. A new question without a
solution here fails the test, so hand-written answers never go in unchecked.
Generated content (A5) carries its own solution_expr and is checked in the pipeline.
"""

import json
from pathlib import Path

import pytest
import sympy as sp

from pipeline.answer import parse_answer

ROOT = Path(__file__).resolve().parents[2]
CONTENT = json.loads((ROOT / "content" / "content.json").read_text(encoding="utf-8"))

x, a = sp.symbols("x a")
R = sp.Rational


def d_at(expr, at):
    return sp.diff(expr, x).subs(x, at)


def box_value(lhs, rhs_with_box, box, candidates=range(-20, 21)):
    """Find the unique integer for the box so that lhs == rhs identically in x."""
    hits = [n for n in candidates if sp.simplify(lhs - rhs_with_box.subs(box, n)) == 0]
    assert len(hits) == 1, hits
    return hits[0]


B = sp.Symbol("box")

SOLUTIONS = {
    "int_mul_1": 7 * 8,
    "int_mul_2": 12 * 6,
    "int_mul_3": 9 * 14,
    "neg_numbers_1": -3 + 8,
    "neg_numbers_2": 4 - 9,
    "neg_numbers_3": (-6) * (-4),
    "frac_concept_1": R(3, 8),
    "frac_concept_2": R(1, 4) * 12,
    "frac_concept_3": 1 / R(1, 8),
    "frac_equiv_1": sp.solve(sp.Eq(R(2, 3), B / 12), B)[0],
    "frac_equiv_2": sp.solve(sp.Eq(R(18, 24), 3 / B), B)[0],
    "frac_equiv_3": R(3, 4) * 20,
    "order_ops_1": 3 + 4 * 5,
    "order_ops_2": (2 + 3) * 4 - 1,
    "order_ops_3": 10 - 2 * 3 + 1,
    "powers_1": 2**5,
    "powers_2": sp.degree(x**3 * x**4, x),
    "powers_3": 4**3,
    "area_rect_1": 7 * 3,
    "area_rect_2": 9 * 6,
    "area_rect_3": 12 * 5,
    "frac_add_1": R(1, 3) + R(1, 4),
    "frac_add_2": R(2, 5) + R(1, 10),
    "frac_add_3": R(1, 2) + R(1, 6),
    "frac_mul_1": R(2, 3) * R(3, 4),
    "frac_mul_2": R(3, 5) * 10,
    "frac_mul_3": R(1, 2) * R(4, 7),
    "var_expr_1": (3 * x + 2).subs(x, 5),
    "var_expr_2": (2 * (x + 3)).subs(x, 4),
    "var_expr_3": sp.Poly(4 * a + 3 * a - a, a).coeffs()[0],
    "area_rect_word_1": 5 * 3,
    "area_rect_word_2": 6 * 4,
    "area_rect_word_3": R(32, 8),
    "alg_frac_1": box_value(1 / x + 1 / (x + 1), (B * x + 1) / (x * (x + 1)), B),
    "alg_frac_2": box_value(x / 2 + x / 3, B * x / 6, B),
    "alg_frac_3": box_value(3 / x - 1 / (2 * x), B / (2 * x), B),
    "func_concept_1": (2 * x + 3).subs(x, 4),
    "func_concept_2": (5 - x).subs(x, -2),
    "func_concept_3": (3 * x - 4).subs(x, 0),
    "deriv_concept_1": d_at(3 * x - 1, 2),  # tangent slope
    "deriv_concept_2": d_at(5 * x + 2, 0),
    "deriv_concept_3": ((4 * x + 1).subs(x, 3) - (4 * x + 1).subs(x, 1)) / (3 - 1),
    "deriv_power_1": d_at(x**3, 2),
    "deriv_power_2": d_at(4 * x**2, 3),
    "deriv_power_3": d_at(1 / x, 2),
    "deriv_sum_1": 3 + 5,
    "deriv_sum_2": 4 - (-1),
    "deriv_sum_3": 2 + 7,
    "deriv_product_1": 1 * 4 + 3 * 5,  # u'v + uv'
    "deriv_product_2": 3 * 5 + 2 * (-1),
    "deriv_product_3": d_at(x * (x + 1), 3),
    "deriv_quotient_1": R(3 * 1 - 2 * 4, 1**2),  # (u'v - uv') / v^2
    "deriv_quotient_2": d_at(x / (x + 1), 1),
    "deriv_quotient_3": d_at((x + 2) / x, 2),
    "frac_add_r1": R(1, 2) + R(1, 5),
    "frac_add_r2": R(2, 3) + R(1, 6),
    "alg_frac_r1": box_value(1 / x + 1 / (2 * x), B / (2 * x), B),
    "alg_frac_r2": box_value(2 / x + 1 / (x - 1), (B * x - 2) / (x * (x - 1)), B),
    "deriv_quotient_r1": d_at(1 / x + 1 / (x + 1), 1),
    "deriv_quotient_r2": d_at(x / (x + 1) + x / (x + 2), 1),
    "entry_derivative": d_at(x / (x + 1) - 1 / x, 2),
    "entry_rectangle": 8 * 5,
}

ITEMS = {q["id"]: q for q in CONTENT["questions"]} | {
    e["id"]: e for e in CONTENT["entries"] if "answer" in e
}


@pytest.mark.parametrize("item_id", sorted(ITEMS))
def test_answer_matches_sympy(item_id):
    assert item_id in SOLUTIONS, f"add a sympy solution for {item_id}"
    stored = parse_answer(ITEMS[item_id]["answer"])
    expected = sp.Rational(SOLUTIONS[item_id])
    assert sp.Rational(stored.numerator, stored.denominator) == expected


def test_no_stale_solutions():
    assert set(SOLUTIONS) <= set(ITEMS)


def test_leo_attempt_is_add_tops_bottoms():
    """Leo's attempt 2/13 comes from adding 1/9 + 1/4 top-to-top and bottom-to-bottom."""
    entry = ITEMS["entry_derivative"]
    assert parse_answer(entry["attempt"]) == parse_answer("2/13")
    assert d_at(x / (x + 1), 2) == R(1, 9) and d_at(-1 / x, 2) == R(1, 4)


def test_rectangle_attempt_is_the_perimeter():
    assert parse_answer(ITEMS["entry_rectangle"]["attempt"]) == 2 * (8 + 5)
