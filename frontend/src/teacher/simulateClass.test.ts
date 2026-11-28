import { describe, expect, it } from 'vitest';
import fixtureJson from '../content/fixture/content.json';
import { parseContent } from '../content/load';
import type { Diagnosis } from '../engine/types';
import { languageBarrierLikely } from '../pages/flow';
import {
  CLASS_SIZE,
  CLEAR_CONFIDENCE,
  simulateClass,
  summarize,
  type SimulatedLearner,
} from './simulateClass';

const content = parseContent(fixtureJson).content;

describe('simulateClass', () => {
  it('simulates 24 learners by default', () => {
    const s = simulateClass(content);
    expect(s.size).toBe(CLASS_SIZE);
    expect(s.learners).toHaveLength(24);
  });

  it('is deterministic with a fixed seed', () => {
    expect(simulateClass(content, { seed: 7 })).toEqual(simulateClass(content, { seed: 7 }));
    expect(simulateClass(content)).toEqual(simulateClass(content));
  });

  it('gives a different class for a different seed', () => {
    const a = simulateClass(content, { seed: 1 }).learners.map((l) => [l.thinkLang, l.truth]);
    const b = simulateClass(content, { seed: 2 }).learners.map((l) => [l.thinkLang, l.truth]);
    expect(a).not.toEqual(b);
  });

  it('has aggregates that add up', () => {
    for (const seed of [2026, 1, 99]) {
      const s = simulateClass(content, { seed });
      const { concept, language, none, unclear } = s.groups;
      expect(concept + language + none + unclear).toBe(s.size);
      const rootTotal = s.rootCounts.reduce((sum, c) => sum + c.count, 0);
      expect(rootTotal).toBe(concept);
      expect(s.reteachOrder.reduce((sum, c) => sum + c.count, 0)).toBe(concept);
      expect(s.languageBarrierCount).toBe(
        s.learners.filter((l) => languageBarrierLikely(l.diagnosis)).length,
      );
      expect(s.languageBarrierShare).toBeCloseTo(s.languageBarrierCount / s.size, 12);
      for (const c of s.rootCounts) expect(c.share).toBeCloseTo(c.count / s.size, 12);
      for (let i = 1; i < s.reteachOrder.length; i++) {
        expect(s.reteachOrder[i - 1]?.count).toBeGreaterThanOrEqual(s.reteachOrder[i]?.count ?? 0);
      }
    }
  });

  it('only creates a language barrier for learners who think in another language', () => {
    const s = simulateClass(content, { seed: 3 });
    for (const l of s.learners) {
      if (l.thinkLang === l.classLang) expect(l.truth.langBarrier).toBe(false);
    }
  });

  it('counts matches with the simulated truth', () => {
    const s = simulateClass(content);
    expect(s.matchedTruthCount).toBe(s.learners.filter((l) => l.matchedTruth).length);
  });

  it('never counts a weak guess as a starting point', () => {
    const s = simulateClass(content);
    const clearRoots = s.learners.filter(
      (l) => l.diagnosis.outcome === 'concept' && l.diagnosis.confidence >= CLEAR_CONFIDENCE,
    ).length;
    expect(s.rootCounts.reduce((sum, c) => sum + c.count, 0)).toBe(clearRoots);
    expect(s.groups.unclear).toBe(
      s.learners.filter((l) => l.diagnosis.confidence < CLEAR_CONFIDENCE).length,
    );
  });

  it('shows every used entry concept on the map', () => {
    const s = simulateClass(content);
    expect(s.mapConceptIds).toContain('deriv_quotient');
    expect(s.mapConceptIds).toContain('area_rect_word');
  });
});

describe('summarize', () => {
  const diag = (d: Partial<Diagnosis>): Diagnosis => ({
    outcome: 'none',
    root: null,
    languageBarrier: false,
    confidence: 0.95,
    pLanguageBarrier: 0,
    mastered: [],
    blockingTermIds: [],
    questionsAsked: 3,
    ...d,
  });
  const learner = (index: number, d: Partial<Diagnosis>): SimulatedLearner => ({
    index,
    entryId: 'entry_derivative',
    thinkLang: 'en',
    classLang: 'de',
    seed: index,
    truth: { root: 'none', langBarrier: false },
    diagnosis: diag(d),
    matchedTruth: false,
  });

  it('ranks reteach concepts by count, ties in content order', () => {
    const s = summarize(content, 0, [
      learner(0, { outcome: 'concept', root: 'alg_frac' }),
      learner(1, { outcome: 'concept', root: 'frac_add', languageBarrier: true }),
      learner(2, { outcome: 'concept', root: 'alg_frac' }),
      learner(3, { outcome: 'concept', root: 'frac_equiv' }),
      learner(4, { outcome: 'language', languageBarrier: true }),
      learner(5, { outcome: 'none' }),
      learner(6, { outcome: 'concept', root: 'frac_concept', confidence: 0.3 }),
      learner(7, { outcome: 'none', pLanguageBarrier: 0.6, confidence: 0.4 }),
    ]);
    expect(s.reteachOrder.map((c) => [c.conceptId, c.count])).toEqual([
      ['alg_frac', 2],
      ['frac_equiv', 1],
      ['frac_add', 1],
    ]);
    expect(s.groups).toEqual({ concept: 4, language: 1, none: 1, unclear: 2 });
    expect(s.rootCounts.find((c) => c.conceptId === 'frac_concept')?.count).toBe(0);
    expect(s.languageBarrierCount).toBe(3);
    expect(s.languageBarrierShare).toBeCloseTo(3 / 8, 12);
  });

  it("counts an 'unknown' result (nothing asked) as unclear, never as a starting point", () => {
    const s = summarize(content, 0, [
      learner(0, { outcome: 'unknown', confidence: 0.95, questionsAsked: 0 }),
      learner(1, { outcome: 'concept', root: 'alg_frac' }),
    ]);
    expect(s.groups).toEqual({ concept: 1, language: 0, none: 0, unclear: 1 });
    expect(s.reteachOrder.map((c) => c.conceptId)).toEqual(['alg_frac']);
  });
});
