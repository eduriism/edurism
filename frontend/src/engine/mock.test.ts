import { describe, expect, it } from 'vitest';
import fixture from '../content/fixture/content.json';
import fixtureV2 from '../content/fixture/content-v2.json';
import { parseContent } from '../content/load';
import type { Content } from '../content/types';
import { createEngine } from './mock';
import type { Ask, Engine, EngineOptions } from './types';

const content: Content = parseContent(fixture).content;
const conceptOf = (questionId: string) =>
  content.questions.find((q) => q.id === questionId)?.concept;

const leo: EngineOptions = {
  entryId: 'entry_derivative',
  thinkLang: 'en',
  classLang: 'de',
  seed: 2026,
};
const rect: EngineOptions = {
  entryId: 'entry_rectangle',
  thinkLang: 'tr',
  classLang: 'de',
  seed: 2026,
};

/** Answers until the engine stops; returns the asks in order. */
function run(engine: Engine, correct: (ask: Ask) => boolean): Ask[] {
  const asks: Ask[] = [];
  for (let ask = engine.next(); ask !== null; ask = engine.next()) {
    asks.push(ask);
    engine.answer(ask, correct(ask));
  }
  return asks;
}

describe('mock engine', () => {
  it('claims nothing when no question has text in the class language', () => {
    const engine = createEngine(content, { ...leo, thinkLang: 'fr', classLang: 'fr' });
    expect(engine.next()).toBeNull();
    expect(engine.result()).toMatchObject({
      outcome: 'unknown',
      root: null,
      languageBarrier: false,
      mastered: [],
      blockingTermIds: [],
      questionsAsked: 0,
    });
  });

  it('walks down the map to the deepest wrong concept, asking each in both languages', () => {
    const engine = createEngine(content, leo);
    const asks = run(engine, () => false);
    expect(asks.filter((a) => a.lang === 'class').map((a) => conceptOf(a.questionId))).toEqual([
      'deriv_quotient',
      'alg_frac',
      'frac_add',
    ]);
    // Each wrong class-language answer is followed by the same question in the think language.
    expect(asks.map((a) => a.lang)).toEqual(['class', 'think', 'class', 'think', 'class', 'think']);
    expect(engine.done()).toBe(true);

    const result = engine.result();
    expect(result.outcome).toBe('concept');
    expect(result.root).toBe('frac_add');
    expect(result.languageBarrier).toBe(false);
    expect(result.questionsAsked).toBe(6);
    expect(result.confidence).toBeGreaterThanOrEqual(0.9);
    expect(result.mastered).toContain('frac_equiv');
    expect(result.mastered).toContain('var_expr');
    expect(result.mastered).not.toContain('frac_add');
    expect(result.mastered).not.toContain('alg_frac');
    expect(result.mastered).not.toContain('deriv_quotient');
  });

  it('asks only the class language when think and class language are the same', () => {
    const engine = createEngine(content, { ...leo, thinkLang: 'de' });
    const asks = run(engine, () => false);
    expect(asks.map((a) => a.lang)).toEqual(['class', 'class', 'class']);
    expect(engine.result().root).toBe('frac_add');
  });

  it('stops at the first concept answered right', () => {
    const engine = createEngine(content, { ...leo, thinkLang: 'de' });
    const asks = run(engine, (a) => conceptOf(a.questionId) !== 'deriv_quotient');
    expect(asks).toHaveLength(2);
    expect(engine.result().root).toBe('deriv_quotient');
  });

  it('works with any content (v2 fixture)', () => {
    const v2 = parseContent(fixtureV2).content;
    const engine = createEngine(v2, {
      entryId: 'entry_area_rect',
      thinkLang: 'de',
      classLang: 'de',
      seed: 1,
    });
    const asks = run(engine, () => false);
    expect(asks.map((a) => v2.questions.find((q) => q.id === a.questionId)?.concept)).toEqual([
      'ccss_3_md_c_7_b',
      'ccss_3_md_c_7_a',
      'ccss_3_md_c_6',
    ]);
    expect(engine.result().root).toBe('ccss_3_md_c_6');
  });

  it('asks the rectangle in class, then think language, and ends with language', () => {
    const engine = createEngine(content, rect);
    const asks = run(engine, (a) => a.lang === 'think');
    expect(asks).toHaveLength(2);
    expect(asks[0]?.lang).toBe('class');
    expect(asks[1]).toEqual({ questionId: asks[0]?.questionId, lang: 'think' });

    const result = engine.result();
    expect(result.outcome).toBe('language');
    expect(result.root).toBeNull();
    expect(result.languageBarrier).toBe(true);
    expect(result.pLanguageBarrier).toBeGreaterThan(0.5);
    expect(result.blockingTermIds.length).toBeGreaterThan(0);
    expect(result.mastered).toEqual(expect.arrayContaining(['area_rect_word', 'area_rect']));
  });

  it('gives the rectangle outcome none without a separate think language', () => {
    const engine = createEngine(content, { ...rect, thinkLang: 'de' });
    const asks = run(engine, () => true);
    expect(asks.every((a) => a.lang === 'class')).toBe(true);
    expect(engine.result().outcome).toBe('none');
    expect([...engine.posterior().keys()].every((h) => h.endsWith('|0'))).toBe(true);
  });

  it('respects hasText for the think language', () => {
    const engine = createEngine(content, { ...rect, hasText: (_id, lang) => lang === 'de' });
    const asks = run(engine, () => true);
    expect(asks.every((a) => a.lang === 'class')).toBe(true);
  });

  it('is deterministic and keeps a history', () => {
    const a = createEngine(content, leo);
    const b = createEngine(content, { ...leo, seed: 7 });
    expect(run(a, () => false)).toEqual(run(b, () => false));
    expect(a.history().map((h) => h.correct)).toEqual([false, false, false, false, false, false]);
  });

  it('has a posterior that sums to 1 with the top hypothesis on frac_add', () => {
    const engine = createEngine(content, leo);
    run(engine, () => false);
    const post = engine.posterior();
    const total = [...post.values()].reduce((s, p) => s + p, 0);
    expect(total).toBeCloseTo(1, 9);
    const top = [...post.entries()].sort((x, y) => y[1] - x[1])[0];
    expect(top?.[0]).toBe('frac_add|0');
  });

  it('rejects answers to the wrong ask and after stopping', () => {
    const engine = createEngine(content, leo);
    expect(() => {
      engine.answer({ questionId: 'nope', lang: 'class' }, true);
    }).toThrow();
    run(engine, () => true);
    expect(engine.next()).toBeNull();
    expect(() => {
      engine.answer({ questionId: 'frac_add_1', lang: 'class' }, true);
    }).toThrow();
  });

  it('throws for an unknown entry', () => {
    expect(() => createEngine(content, { ...leo, entryId: 'entry_missing' })).toThrow();
  });
});
