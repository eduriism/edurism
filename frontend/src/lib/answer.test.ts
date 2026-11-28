import { describe, expect, it } from 'vitest';

import { answersEqual, isCorrect, normalizeAnswer, parseAnswer, parseFraction } from './answer';
import { fraction, fractionToString } from './fraction';

// The shared cases (BUILD_PLAN 1.4), the same file backend/tests/test_answer.py runs, so the
// two parsers can't drift apart. 'reject' = "I couldn't read that".
import shared from '../../../backend/tests/fixtures/answers.json';

const CASES: { accept: { input: string; num: number; den: number }[]; reject: string[] } = shared;

describe('parseFraction (shared cases)', () => {
  it.each(CASES.accept)('$input → $num/$den', ({ input, num, den }) => {
    const f = parseFraction(input);
    expect(f === null ? null : fractionToString(f)).toBe(den === 1 ? String(num) : `${num}/${den}`);
  });

  it.each(CASES.reject)('rejects %j', (input) => {
    expect(parseFraction(input)).toBeNull();
  });

  it('has cases for mixed numbers, thousands separators and the whitespace class', () => {
    for (const r of ['1 1/2', '-2 3/4', '1,200', '1.200', '12.500', '5\x1c', '\x855']) {
      expect(CASES.reject).toContain(r);
    }
    expect(CASES.accept.map((c) => c.input)).toContain('1\u200b/2');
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
