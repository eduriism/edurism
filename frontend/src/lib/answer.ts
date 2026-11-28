/**
 * Answer parser (BUILD_PLAN 1.4). Must behave exactly like the Python
 * `answer.py`; shared cases live in `backend/tests/fixtures/answers.json`.
 *
 * Steps: trim, remove all whitespace (incl. NBSP, thin space), map `−`
 * (U+2212) and `–` (U+2013) to `-`, map a decimal comma to a dot. Accept an
 * optional sign followed by an integer, a decimal, or `a/b` with integers
 * (`b ≠ 0`). The result is an exact reduced fraction; floats are never used.
 */
import { fraction, fractionEquals, type Fraction } from './fraction';

export type { Fraction } from './fraction';

export type ParseError = 'empty' | 'unreadable' | 'zero_denominator';

export type ParseResult =
  | { readonly ok: true; readonly value: Fraction }
  | { readonly ok: false; readonly error: ParseError };

const INTEGER = /^([+-]?)(\d+)$/;
const DECIMAL = /^([+-]?)(\d*)\.(\d+)$/;
const RATIO = /^([+-]?)(\d+)\/(\d+)$/;

/** Whitespace removal + sign/comma normalisation (exported for tests). */
export function normalizeAnswer(raw: string): string {
  return raw
    .trim()
    .replace(/[\s\u00a0\u2009\u202f\u200b\ufeff]+/g, '')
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
  const s = normalizeAnswer(raw);
  if (s === '') return { ok: false, error: 'empty' };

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
