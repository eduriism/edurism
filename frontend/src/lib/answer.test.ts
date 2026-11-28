import { describe, expect, it } from 'vitest';

import { answersEqual, isCorrect, normalizeAnswer, parseAnswer, parseFraction } from './answer';
import { fraction, fractionToString } from './fraction';

/**
 * Inline copy of the shared cases (BUILD_PLAN 1.4) until A1 lands
 * `backend/tests/fixtures/answers.json`. `null` = "I couldn't read that".
 */
const CASES: ReadonlyArray<{ input: string; expected: string | null }> = [
  { input: '0,5', expected: '1/2' },
  { input: '0.5', expected: '1/2' },
  { input: '1/2', expected: '1/2' },
  { input: '2/4', expected: '1/2' },
  { input: ' 1 / 2 ', expected: '1/2' },
  { input: '−1/2', expected: '-1/2' },
  { input: '− 1/2', expected: '-1/2' },
  { input: '–1/2', expected: '-1/2' },
  { input: '-0,5', expected: '-1/2' },
  { input: '-0.5', expected: '-1/2' },
  { input: '7/12', expected: '7/12' },
  { input: '14/24', expected: '7/12' },
  { input: '3', expected: '3' },
  { input: '-3', expected: '-3' },
  { input: '6/2', expected: '3' },
  { input: '0', expected: '0' },
  { input: '-0', expected: '0' },
  { input: '0/5', expected: '0' },
  { input: '1,25', expected: '5/4' },
  { input: '0.125', expected: '1/8' },
  { input: '2.50', expected: '5/2' },
  { input: '1 000', expected: '1000' },
  { input: '1 / 4', expected: '1/4' },
  { input: '1/0', expected: null },
  { input: '', expected: null },
  { input: '   ', expected: null },
  { input: 'abc', expected: null },
  { input: '1/2/3', expected: null },
  { input: '1..5', expected: null },
  { input: '1.5/2', expected: null },
  { input: '1/-2', expected: null },
  { input: '--1', expected: null },
  { input: 'x=1/2', expected: null },
  { input: '1e3', expected: null },
  { input: '½', expected: null },
  { input: '/2', expected: null },
  { input: '2/', expected: null },
];

describe('parseFraction (shared cases)', () => {
  it.each(CASES)('$input → $expected', ({ input, expected }) => {
    const f = parseFraction(input);
    expect(f === null ? null : fractionToString(f)).toBe(expected);
  });
});

describe('parseAnswer', () => {
  it('returns a reduced fraction with a positive denominator', () => {
    expect(parseAnswer('-6/8')).toEqual({ ok: true, value: fraction(BigInt(-3), BigInt(4)) });
  });

  it('distinguishes error kinds', () => {
    expect(parseAnswer('')).toEqual({ ok: false, error: 'empty' });
    expect(parseAnswer(' \t\n ')).toEqual({ ok: false, error: 'empty' });
    expect(parseAnswer('1/0')).toEqual({ ok: false, error: 'zero_denominator' });
    expect(parseAnswer('-0/0')).toEqual({ ok: false, error: 'zero_denominator' });
    expect(parseAnswer('hello')).toEqual({ ok: false, error: 'unreadable' });
  });

  it('is exact for long decimals (no floats)', () => {
    const r = parseFraction('0.1000000000000000000001');
    expect(r && fractionToString(r)).toBe('1000000000000000000001/10000000000000000000000');
    expect(answersEqual('0.1', '1/10')).toBe(true);
    expect(answersEqual('0.30000000000000004', '0.3')).toBe(false);
  });
});

describe('normalizeAnswer', () => {
  it('strips whitespace and maps minus signs and commas', () => {
    expect(normalizeAnswer(' − 0 , 5 ')).toBe('-0.5');
    expect(normalizeAnswer('–1 / 2')).toBe('-1/2');
  });
});

describe('answersEqual / isCorrect', () => {
  it('treats 0,5 = 0.5 = 1/2 = 2/4', () => {
    for (const a of ['0,5', '0.5', '1/2', '2/4']) {
      for (const b of ['0,5', '0.5', '1/2', '2/4']) {
        expect(answersEqual(a, b)).toBe(true);
      }
    }
  });

  it('grades against a content answer string', () => {
    expect(isCorrect('14/24', '7/12')).toBe(true);
    expect(isCorrect('2/7', '7/12')).toBe(false);
    expect(isCorrect('-0,5', '-1/2')).toBe(true);
    expect(isCorrect('0.5', '-1/2')).toBe(false);
  });

  it('grades against a parsed fraction', () => {
    const half = fraction(BigInt(1), BigInt(2));
    expect(half).not.toBeNull();
    if (half) expect(isCorrect('2/4', half)).toBe(true);
  });

  it('returns null (not false) when the input cannot be read', () => {
    expect(isCorrect('', '1/2')).toBeNull();
    expect(isCorrect('abc', '1/2')).toBeNull();
    expect(isCorrect('1/0', '1/2')).toBeNull();
  });

  it('never matches unreadable inputs with each other', () => {
    expect(answersEqual('abc', 'abc')).toBe(false);
  });
});
