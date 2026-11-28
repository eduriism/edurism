/**
 * Answer parser (BUILD_PLAN 1.4). Must behave exactly like the Python
 * `backend/pipeline/answer.py`; shared cases live in `backend/tests/fixtures/answers.json`.
 *
 * Steps: a mixed number (`1 1/2`) is unreadable; remove all whitespace (the explicit
 * WHITESPACE class, the same as in Python: the languages' own `\s` differ); map `−` (U+2212)
 * and `–` (U+2013) to `-`; map a decimal comma to a dot; an ambiguous thousands separator
 * (`1,200`, `1.200`) is unreadable. Accept an optional sign followed by an integer, a decimal,
 * or `a/b` with integers (`b ≠ 0`). The result is an exact reduced fraction; floats are never used.
 */
import { fraction, fractionEquals, type Fraction } from './fraction';

export type { Fraction } from './fraction';

export type ParseError = 'empty' | 'unreadable' | 'zero_denominator';

export type ParseResult =
  | { readonly ok: true; readonly value: Fraction }
  | { readonly ok: false; readonly error: ParseError };

// tab, LF, VT, FF, CR, space, NBSP, ogham space, U+2000-U+200B, line/paragraph separator,
// narrow NBSP, medium math space, ideographic space, BOM.
const WS =
  '\\t\\n\\v\\f\\r \\u00a0\\u1680\\u2000-\\u200b\\u2028\\u2029\\u202f\\u205f\\u3000\\ufeff';
const WHITESPACE = new RegExp(`[${WS}]+`, 'g');
const MIXED_NUMBER = new RegExp(
  `^[${WS}]*[+\\-\\u2212\\u2013]?[${WS}]*[0-9]+[${WS}]+[0-9]+[${WS}]*/[${WS}]*[0-9]+[${WS}]*$`,
);
const THOUSANDS = /^[+-]?[1-9][0-9]{0,2}(?:[.,][0-9]{3})+$/;
const INTEGER = /^([+-]?)([0-9]+)$/;
const DECIMAL = /^([+-]?)([0-9]*)\.([0-9]+)$/;
const RATIO = /^([+-]?)([0-9]+)\/([0-9]+)$/;

/** Whitespace removal + sign/comma normalisation (exported for tests). */
export function normalizeAnswer(raw: string): string {
  return raw
    .replace(WHITESPACE, '')
    .replace(/[\u2212\u2013]/g, '-')
    .replace(/,/g, '.');
}

function signed(sign: string, n: bigint): bigint {
  return sign === '-' ? -n : n;
}

function ok(value: Fraction | null): ParseResult {
  return value ? { ok: true, value } : { ok: false, error: 'zero_denominator' };
}

/** Parse a learner's answer. Never throws. */
export function parseAnswer(raw: string): ParseResult {
  if (MIXED_NUMBER.test(raw)) return { ok: false, error: 'unreadable' };
  const s = normalizeAnswer(raw);
  if (s === '') return { ok: false, error: 'empty' };
  if (THOUSANDS.test(s)) return { ok: false, error: 'unreadable' };

  let m = INTEGER.exec(s);
  if (m) return ok(fraction(signed(m[1] ?? '', BigInt(m[2] ?? '0'))));

  m = DECIMAL.exec(s);
  if (m) {
    const intPart = m[2] ?? '';
    const fracPart = m[3] ?? '';
    const num = BigInt((intPart === '' ? '0' : intPart) + fracPart);
    const den = BigInt('1' + '0'.repeat(fracPart.length));
    return ok(fraction(signed(m[1] ?? '', num), den));
  }

  m = RATIO.exec(s);
  if (m) {
    return ok(fraction(signed(m[1] ?? '', BigInt(m[2] ?? '0')), BigInt(m[3] ?? '1')));
  }

  return { ok: false, error: 'unreadable' };
}

/** BUILD_PLAN 1.4 shape: exact reduced fraction or `null`. */
export function parseFraction(raw: string): Fraction | null {
  const r = parseAnswer(raw);
  return r.ok ? r.value : null;
}

/** Compare two inputs (e.g. learner input vs. content `answer`) as fractions. */
export function answersEqual(a: string, b: string): boolean {
  const fa = parseFraction(a);
  const fb = parseFraction(b);
  return fa !== null && fb !== null && fractionEquals(fa, fb);
}

/**
 * Grade a learner's input against the expected answer (a string from
 * `content.json` or an already parsed fraction).
 * Returns `null` when the input can't be read: that is "I couldn't read
 * that", never "wrong". Also `null` if `expected` itself can't be parsed.
 */
export function isCorrect(raw: string, expected: string | Fraction): boolean | null {
  const given = parseFraction(raw);
  const want = typeof expected === 'string' ? parseFraction(expected) : expected;
  if (given === null || want === null) return null;
  return fractionEquals(given, want);
}
