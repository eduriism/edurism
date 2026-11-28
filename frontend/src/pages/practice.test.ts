// Gap-step practice question over the real content pack (contract 7c.1).
import { describe, expect, it } from 'vitest';
import real from '../../../content/content.json';
import { parseContent } from '../content/load';
import { createEngine } from '../engine/engine';
import type { Ask } from '../engine/types';
import { freshQuestion, repairLanguage } from './flow';

const index = parseContent(real);
const CLASS = 'de';

/** Small deterministic pseudo-random sequence for scripted learners. */
function lcg(seed: number): () => number {
  let x = seed >>> 0;
  return () => {
    x = (Math.imul(x, 1664525) + 1013904223) >>> 0;
    return x / 2 ** 32;
  };
}

describe('freshQuestion on the real content', () => {
  it('never picks a question answered right, nor repeats the last ask when another fits', () => {
    let checked = 0;
    for (const entry of index.content.entries) {
      for (const think of ['tr', 'en', 'de']) {
        for (let seed = 1; seed <= 40; seed++) {
          const rand = lcg(seed * 7919);
          const pWrong = [0.2, 0.5, 0.8, 1][seed % 4] ?? 0.5;
          const engine = createEngine(index.content, {
            entryId: entry.id,
            thinkLang: think,
            classLang: CLASS,
            seed: 2026,
          });
          const answers: { ask: Ask; correct: boolean }[] = [];
          for (let ask = engine.next(); ask !== null; ask = engine.next()) {
            const correct = rand() >= pWrong;
            engine.answer(ask, correct);
            answers.push({ ask, correct });
          }
          const d = engine.result();
          if (d.outcome !== 'concept' || d.root === null) continue;
          const pick = freshQuestion(index, d.root, answers);
          const last = answers[answers.length - 1];
          if (!pick || !last) continue;
          const shownLang = pick.inClass ? CLASS : repairLanguage(d, think, CLASS);
          const lastLang = last.ask.lang === 'class' ? CLASS : think;
          expect(pick.question.concept).toBe(d.root);
          const where = `${entry.id} think=${think} seed=${seed}`;
          const asked = answers.filter((x) => x.ask.questionId === pick.question.id);
          // Contract 7c.1: unasked, else not asked in the class language, else answered wrong.
          // Never a question that was only ever answered right.
          if (asked.length > 0 && !pick.inClass) {
            expect(
              asked.some((x) => !x.correct),
              where,
            ).toBe(true);
          }
          // The last asked question again, in the same language, only when nothing else fits:
          // no unasked question, none missing the class language, no other wrong one.
          if (pick.question.id === last.ask.questionId && shownLang === lastLang) {
            const qs = index.questionsByConcept.get(d.root) ?? [];
            const others = qs.filter((q) => q.id !== last.ask.questionId);
            const askedIds = new Set(answers.map((x) => x.ask.questionId));
            const classIds = new Set(
              answers.filter((x) => x.ask.lang === 'class').map((x) => x.ask.questionId),
            );
            const wrongIds = new Set(
              answers.filter((x) => !x.correct).map((x) => x.ask.questionId),
            );
            expect(
              others.some((q) => !askedIds.has(q.id) || !classIds.has(q.id) || wrongIds.has(q.id)),
              where,
            ).toBe(false);
          }
          checked++;
        }
      }
    }
    expect(checked).toBeGreaterThan(50);
  });

  it('prefers a question never asked, then one not asked in the class language', () => {
    const qs = index.questionsByConcept.get('ccss_6_ee_b_7') ?? [];
    const [a, b] = qs;
    if (!a || !b) throw new Error('need two questions');
    const all = qs.map((q) => ({
      ask: { questionId: q.id, lang: 'think' as const },
      correct: true,
    }));
    expect(freshQuestion(index, 'ccss_6_ee_b_7', [])?.question.id).toBe(a.id);
    // a was asked last: b wins.
    expect(
      freshQuestion(index, 'ccss_6_ee_b_7', [
        { ask: { questionId: a.id, lang: 'class' }, correct: false },
      ])?.question.id,
    ).toBe(b.id);
    // Everything asked in the think language only: fallback 2, shown in the class language.
    const pick = freshQuestion(index, 'ccss_6_ee_b_7', all);
    expect(pick?.inClass).toBe(true);
    expect(pick?.question.id).not.toBe(all[all.length - 1]?.ask.questionId);
  });
});
