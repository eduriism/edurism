import { describe, expect, it } from 'vitest';
import fixture from '../content/fixture/content.json';
import { parseContent } from '../content/load';
import { idsToTranslate, sourceTags, textFor } from './prefetch';
import type { Translation, Translator } from './translate';

const { content } = parseContent(fixture);

function fakeTranslator(entries: Translation[]): Translator {
  return {
    enabled: true,
    cached: (id, lang) => entries.find((t) => t.questionId === id && t.lang === lang) ?? null,
    translate: () => Promise.resolve(null),
    prefetch: () => Promise.resolve([]),
    settled: () => true,
    setSourceTags: () => undefined,
  };
}

describe('idsToTranslate', () => {
  it('lists the entry and every question on its concepts for an unprepared language', () => {
    const ids = idsToTranslate(content, 'entry_rectangle', 'ar', 'de');
    expect(ids).toEqual(['entry_rectangle', 'area_rect_1', 'area_rect_word_1', 'area_rect_word_2']);
  });

  it('includes prerequisite questions in content order', () => {
    const ids = idsToTranslate(content, 'entry_derivative', 'ar', 'de');
    expect(ids[0]).toBe('entry_derivative');
    expect(ids).toContain('frac_add_1');
    expect(ids).toContain('deriv_quotient_1');
    expect(ids).not.toContain('area_rect_1');
  });

  it('is empty for prepared languages, the class language or no choice yet', () => {
    expect(idsToTranslate(content, 'entry_rectangle', 'tr', 'de')).toEqual([]);
    expect(idsToTranslate(content, 'entry_rectangle', 'de', 'de')).toEqual([]);
    expect(idsToTranslate(content, null, 'ar', 'de')).toEqual([]);
    expect(idsToTranslate(content, 'entry_rectangle', null, 'de')).toEqual([]);
    expect(idsToTranslate(content, 'nope', 'ar', 'de')).toEqual([]);
  });
});

describe('textFor', () => {
  const tr = fakeTranslator([
    { questionId: 'q1', lang: 'ar', text: 'نص', keyTerms: [], status: 'machine' },
  ]);

  it('prefers prepared text and marks it as not auto-translated', () => {
    expect(textFor({ ar: 'جاهز', de: 'x' }, 'q1', ['ar'], tr)).toEqual({
      text: 'جاهز',
      lang: 'ar',
      auto: false,
    });
  });

  it('uses a cached machine translation and marks it', () => {
    expect(textFor({ de: 'x' }, 'q1', ['ar', 'de'], tr)).toEqual({
      text: 'نص',
      lang: 'ar',
      auto: true,
    });
  });

  it('falls back through the languages', () => {
    expect(textFor({ de: 'x' }, 'q2', ['ar', 'de'], tr)).toEqual({
      text: 'x',
      lang: 'de',
      auto: false,
    });
    expect(textFor({}, 'q2', ['ar'], tr)).toBeNull();
  });
});

describe('sourceTags', () => {
  it('tags every question and entry, and changes only when the English source changes', () => {
    const tags = sourceTags(content);
    for (const q of content.questions) expect(tags.get(q.id)).toMatch(/^[0-9a-f]{8}$/);
    for (const e of content.entries) expect(tags.get(e.id)).toMatch(/^[0-9a-f]{8}$/);
    expect(sourceTags(content)).toEqual(tags);

    const [first, ...rest] = content.questions;
    if (!first) throw new Error('fixture has no questions');
    const changedText = { ...first, text: { ...first.text, en: `${first.text.en ?? ''} (new)` } };
    const otherLang = { ...first, text: { ...first.text, xx: 'only another language' } };
    const changedAnswer = { ...first, answer: `${first.answer}0` };
    const tagOf = (q: typeof first) =>
      sourceTags({ ...content, questions: [q, ...rest] }).get(q.id);
    expect(tagOf(changedText)).not.toBe(tags.get(first.id));
    expect(tagOf(changedAnswer)).not.toBe(tags.get(first.id));
    expect(tagOf(otherLang)).toBe(tags.get(first.id));
  });

  it('changes an entry tag when its key terms or answer change (like the backend hash)', () => {
    const [entry, ...others] = content.entries;
    if (!entry) throw new Error('fixture has no entries');
    const tagOf = (e: typeof entry) =>
      sourceTags({ ...content, entries: [e, ...others] }).get(e.id);
    const base = tagOf({ ...entry, key_terms: [], answer: '3' });
    expect(tagOf({ ...entry, key_terms: [], answer: '4' })).not.toBe(base);
    expect(
      tagOf({ ...entry, key_terms: [{ id: 'area', text: { en: 'area' } }], answer: '3' }),
    ).not.toBe(base);
    expect(tagOf({ ...entry, key_terms: [], answer: '3' })).toBe(base);
  });
});
