import { describe, expect, it } from 'vitest';
import fixture from './fixture/content.json';
import { ContentError, loadContent, localized, parseContent } from './load';

const clone = (): typeof fixture => structuredClone(fixture);

// Section 1.2 of docs/BUILD_PLAN.md.
const PLAN_CONCEPTS = {
  0: ['int_mul', 'neg_numbers', 'frac_concept'],
  1: ['frac_equiv', 'order_ops', 'powers', 'area_rect'],
  2: ['frac_add', 'frac_mul', 'frac_div', 'var_expr', 'area_rect_word'],
  3: ['lin_eq', 'alg_frac', 'func_concept'],
  4: ['func_linear', 'deriv_concept'],
  5: ['deriv_power', 'deriv_sum', 'deriv_product'],
  6: ['deriv_quotient'],
};

describe('parseContent', () => {
  it('accepts the fixture and indexes it', () => {
    const index = parseContent(fixture);
    expect(index.concepts.size).toBe(21);
    expect(index.questions.get('frac_add_1')?.answer).toBe('7/12');
    expect(index.entries.get('entry_derivative')?.concept).toBe('deriv_quotient');
    expect(index.repairs.get('frac_add')?.steps.length).toBeGreaterThanOrEqual(3);
    expect(index.questionsByConcept.get('frac_add')?.map((q) => q.id)).toEqual([
      'frac_add_1',
      'frac_add_2',
      'frac_add_3',
      'frac_add_r1',
      'frac_add_r2',
    ]);
  });

  it('uses the concept ids and layers from the build plan', () => {
    const index = parseContent(fixture);
    for (const [layer, ids] of Object.entries(PLAN_CONCEPTS)) {
      for (const id of ids) expect(index.concepts.get(id)?.layer, id).toBe(Number(layer));
    }
  });

  it('has both demo entries and the Leo mistake', () => {
    const index = parseContent(fixture);
    expect(index.entries.get('entry_rectangle')?.concept).toBe('area_rect_word');
    expect(index.questions.get('frac_add_1')?.mistakes).toContainEqual({
      answer: '2/7',
      misconception: 'add_tops_bottoms',
    });
  });

  it('rejects data that breaks the schema', () => {
    const bad = clone() as unknown as { questions: { answer_type: string }[] };
    const first = bad.questions[0];
    if (first) first.answer_type = 'expression';
    expect(() => parseContent(bad)).toThrow(ContentError);
  });

  it('rejects unknown references', () => {
    const bad = clone();
    must(bad.questions[0]).concept = 'nope';
    expect(() => parseContent(bad)).toThrow(/unknown concept "nope"/);

    const bad2 = clone();
    must(must(bad2.repairs[0]).steps[0]).exercises = ['missing_q'];
    expect(() => parseContent(bad2)).toThrow(/unknown question "missing_q"/);
  });

  it('rejects duplicate ids and prerequisite cycles', () => {
    const dup = clone();
    dup.questions.push(must(dup.questions[0]));
    expect(() => parseContent(dup)).toThrow(/Duplicate question/);

    const cyc = clone();
    must(cyc.concepts.find((c) => c.id === 'int_mul')).prereqs = ['deriv_quotient'];
    expect(() => parseContent(cyc)).toThrow(/cycle/);
  });
});

describe('loadContent', () => {
  it('fetches and parses', async () => {
    const fake = (() => Promise.resolve(new Response(JSON.stringify(fixture)))) as typeof fetch;
    const index = await loadContent(fake, '/content/content.json');
    expect(index.content.version).toBe(fixture.version);
  });

  it('throws on HTTP errors', async () => {
    const fake = (() => Promise.resolve(new Response('', { status: 404 }))) as typeof fetch;
    await expect(loadContent(fake, '/x')).rejects.toThrow(/HTTP 404/);
  });
});

describe('localized', () => {
  it('returns the first language with text', () => {
    expect(localized({ de: 'Nenner', en: 'denominator' }, 'uk', 'en')).toEqual({
      text: 'denominator',
      lang: 'en',
    });
    expect(localized({ de: 'Nenner' }, 'uk')).toBeNull();
  });
});

function must<T>(v: T | undefined): T {
  if (v === undefined) throw new Error('fixture is missing an expected item');
  return v;
}
