import { describe, expect, it } from 'vitest';
import { textDirection } from './dir';

describe('textDirection', () => {
  it.each([
    ['ar', 'rtl'],
    ['fa-IR', 'rtl'],
    ['he', 'rtl'],
    ['ur', 'rtl'],
    ['az-Arab', 'rtl'],
    ['de', 'ltr'],
    ['tr', 'ltr'],
    ['sr-Latn', 'ltr'],
    ['not a tag', 'ltr'],
  ])('%s → %s', (lang, dir) => {
    expect(textDirection(lang)).toBe(dir);
  });
});
