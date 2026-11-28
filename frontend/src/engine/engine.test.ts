import { describe, expect, it } from 'vitest';
import fixture from '../content/fixture/content.json';
import { parseContent } from '../content/load';
import type { Content } from '../content/types';
import { conceptClosure, createEngine, MAX_QUESTIONS, STOP_CONFIDENCE } from './engine';
import { mulberry32 } from './rng';
import { simulateLearner } from './simulate';
import type { Ask, Engine, EngineOptions } from './types';

const content: Content = parseContent(fixture).content;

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

function run(engine: Engine, correct: (ask: Ask) => boolean): Ask[] {
  const asks: Ask[] = [];
  for (let ask = engine.next(); ask !== null; ask = engine.next()) {
    asks.push(ask);
    engine.answer(ask, correct(ask));
  }
  return asks;
}

const sumOf = (m: ReadonlyMap<string, number>) => [...m.values()].reduce((a, b) => a + b, 0);

describe('mulberry32', () => {
  it('matches the shared seed-42 fixture (same values as the Python reference in BUILD_PLAN 1.3)', () => {
    // Until backend/tests/fixtures/rng_42.json exists; values checked against the Python snippet.
    const r = mulberry32(42);
    expect([r(), r(), r(), r(), r()]).toEqual([
      0.6011037519201636, 0.44829055899754167, 0.8524657934904099, 0.6697340414393693,
      0.17481389874592423,
    ]);
  });
});

describe('engine', () => {
  it('builds root × language hypotheses with a uniform prior', () => {
    const engine = createEngine(content, rect);
    const post = engine.posterior();
    // area_rect_word, area_rect, int_mul, none × {0, 1}
    expect([...post.keys()]).toEqual([
      'int_mul|0',
      'int_mul|1',
      'area_rect|0',
      'area_rect|1',
      'area_rect_word|0',
      'area_rect_word|1',
      'none|0',
      'none|1',
    ]);
    for (const p of post.values()) expect(p).toBeCloseTo(1 / 8, 15);
  });

  it('drops the language-barrier hypotheses when both languages are the same', () => {
    const engine = createEngine(content, { ...rect, thinkLang: 'de' });
    expect([...engine.posterior().keys()].every((h) => h.endsWith('|0'))).toBe(true);
    expect(run(engine, () => true).every((a) => a.lang === 'class')).toBe(true);
  });

  it('is deterministic and next() is idempotent', () => {
    const a = createEngine(content, leo);
    const b = createEngine(content, leo);
    expect(a.next()).toEqual(a.next());
    const answers = (ask: Ask) => ask.questionId.length % 2 === 0;
    expect(run(a, answers)).toEqual(run(b, answers));
    expect(a.result()).toEqual(b.result());
  });

  it('replays answers without next() calls to the same state', () => {
    const live = createEngine(content, leo);
    run(live, (ask) => ask.lang === 'think');
    const replay = createEngine(content, leo);
    for (const h of live.history()) replay.answer(h.ask, h.correct);
    expect(replay.result()).toEqual(live.result());
  });

  it('keeps the posterior normalised', () => {
    const engine = createEngine(content, leo);
    run(engine, (ask) => ask.lang === 'class');
    expect(sumOf(engine.posterior())).toBeCloseTo(1, 12);
  });

  it('rejects repeated or unknown asks', () => {
    const engine = createEngine(content, leo);
    const ask = engine.next();
    if (!ask) throw new Error('expected an ask');
    engine.answer(ask, false);
    expect(() => {
      engine.answer(ask, false);
    }).toThrow();
    expect(() => {
      engine.answer({ questionId: 'nope', lang: 'class' }, false);
    }).toThrow();
  });
});

describe('demo routes (seed 2026)', () => {
  it('Leo (entry_derivative) → root frac_add', () => {
    const sim = simulateLearner(content, leo, { root: 'frac_add', langBarrier: false });
    expect(sim.diagnosis.outcome).toBe('concept');
    expect(sim.diagnosis.root).toBe('frac_add');
    expect(sim.diagnosis.mastered).not.toContain('frac_add');
    expect(sim.diagnosis.mastered).not.toContain('deriv_quotient');
    expect(sim.diagnosis.mastered).toContain('frac_equiv');
  });

  it('Leo answering like a frac_add learner (no noise) → frac_add', () => {
    const notMastered = new Set(['frac_add', 'alg_frac', 'deriv_quotient']);
    const conceptOf = new Map(content.questions.map((q) => [q.id, q.concept]));
    const engine = createEngine(content, leo);
    run(engine, (ask) => !notMastered.has(conceptOf.get(ask.questionId) ?? ''));
    expect(engine.result().root).toBe('frac_add');
    expect(engine.result().languageBarrier).toBe(false);
  });

  it('rectangle (entry_rectangle) → language barrier with blocking words', () => {
    const sim = simulateLearner(content, rect, { root: 'none', langBarrier: true });
    expect(sim.diagnosis.outcome).toBe('language');
    expect(sim.diagnosis.root).toBeNull();
    expect(sim.diagnosis.languageBarrier).toBe(true);
    expect(sim.diagnosis.confidence).toBeGreaterThanOrEqual(STOP_CONFIDENCE);
    expect(sim.diagnosis.blockingTermIds.length).toBeGreaterThan(0);
    expect(sim.correct).toBe(true);
  });

  it('rectangle answered wrong in German, right in Turkish → language', () => {
    const engine = createEngine(content, rect);
    run(engine, (ask) => ask.lang === 'think');
    const d = engine.result();
    expect(d.outcome).toBe('language');
    expect(d.pLanguageBarrier).toBeGreaterThan(0.9);
  });
});

describe('stop rule', () => {
  it('stops as soon as the top hypothesis reaches 0.90', () => {
    const engine = createEngine(content, rect);
    const asks = run(engine, (ask) => ask.lang === 'think');
    const d = engine.result();
    expect(d.confidence).toBeGreaterThanOrEqual(STOP_CONFIDENCE);
    expect(asks.length).toBeLessThan(6); // 6 actions exist; it stopped early
    // One answer earlier it was still below the threshold.
    const before = createEngine(content, rect);
    for (const h of engine.history().slice(0, -1)) before.answer(h.ask, h.correct);
    expect(Math.max(...before.posterior().values())).toBeLessThan(STOP_CONFIDENCE);
    expect(before.done()).toBe(false);
  });

  it('never asks more than 12 questions', () => {
    // Leo has 20 actions; contradictory answers keep the confidence low.
    const engine = createEngine(content, leo);
    let flip = false;
    const asks = run(engine, () => (flip = !flip));
    expect(asks.length).toBe(MAX_QUESTIONS);
    expect(engine.done()).toBe(true);
    expect(engine.next()).toBeNull();
    expect(engine.result().questionsAsked).toBe(MAX_QUESTIONS);
    expect(() => {
      engine.answer({ questionId: 'frac_add_1', lang: 'class' }, true);
    }).toThrow();
  });

  it('stops when no action is left', () => {
    // Same languages: 3 questions × class only = 3 actions.
    const engine = createEngine(content, { ...rect, thinkLang: 'de' });
    let flip = false;
    const asks = run(engine, () => (flip = !flip));
    expect(asks.length).toBeLessThanOrEqual(3);
    expect(engine.done()).toBe(true);
  });

  it('only asks questions from the entry concept and its prerequisites', () => {
    const closure = new Set(conceptClosure(content, 'deriv_quotient'));
    const conceptOf = new Map(content.questions.map((q) => [q.id, q.concept]));
    const asks = run(createEngine(content, leo), () => false);
    for (const a of asks) expect(closure.has(conceptOf.get(a.questionId) ?? '')).toBe(true);
  });
});

describe('no question possible', () => {
  it('claims nothing when no question has text in the class language', () => {
    const engine = createEngine(content, { ...leo, thinkLang: 'fr', classLang: 'fr' });
    expect(engine.next()).toBeNull();
    expect(engine.done()).toBe(true);
    const d = engine.result();
    expect(d.outcome).toBe('unknown');
    expect(d.root).toBeNull();
    expect(d.languageBarrier).toBe(false);
    expect(d.mastered).toEqual([]);
    expect(d.blockingTermIds).toEqual([]);
    expect(d.questionsAsked).toBe(0);
  });

  it('asks only think-language questions when the class language has no text', () => {
    const engine = createEngine(content, { ...leo, thinkLang: 'en', classLang: 'fr' });
    const asks = run(engine, () => true);
    expect(asks.length).toBeGreaterThan(0);
    expect(asks.every((a) => a.lang === 'think')).toBe(true);
    expect(engine.result().outcome).not.toBe('unknown');
  });
});
