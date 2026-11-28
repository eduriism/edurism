import { describe, expect, it } from 'vitest';
import {
  computeDepths,
  evidenceFromAnswers,
  layoutConceptMap,
  statusOf,
  subgraphIds,
  wrapLabel,
} from './conceptMapLayout';

const concepts = [
  { id: 'frac_concept', prereqs: [] },
  { id: 'frac_equiv', prereqs: ['frac_concept'] },
  { id: 'frac_add', prereqs: ['frac_equiv'] },
  { id: 'var_expr', prereqs: [] },
  { id: 'alg_frac', prereqs: ['frac_add', 'var_expr'] },
  { id: 'deriv_quotient', prereqs: ['alg_frac'] },
  { id: 'area_rect', prereqs: [] },
];

describe('subgraphIds', () => {
  it('returns the entry and its transitive prerequisites in content order', () => {
    expect(subgraphIds(concepts, 'deriv_quotient')).toEqual([
      'frac_concept',
      'frac_equiv',
      'frac_add',
      'var_expr',
      'alg_frac',
      'deriv_quotient',
    ]);
  });

  it('returns nothing for an unknown entry concept', () => {
    expect(subgraphIds(concepts, 'nope')).toEqual([]);
  });
});

describe('computeDepths', () => {
  it('uses the longest prerequisite path', () => {
    const d = computeDepths(concepts);
    expect(d.get('frac_concept')).toBe(0);
    expect(d.get('var_expr')).toBe(0);
    expect(d.get('frac_add')).toBe(2);
    expect(d.get('alg_frac')).toBe(3);
    expect(d.get('deriv_quotient')).toBe(4);
  });

  it('ignores prerequisites outside the given set and survives cycles', () => {
    const d = computeDepths([
      { id: 'a', prereqs: ['b', 'missing'] },
      { id: 'b', prereqs: ['a'] },
    ]);
    expect(d.size).toBe(2);
  });
});

describe('layoutConceptMap', () => {
  const sub = concepts.filter((c) => c.id !== 'area_rect');

  it('puts the entry concept on top and foundations at the bottom', () => {
    const layout = layoutConceptMap(sub);
    const y = (id: string) => layout.nodes.find((n) => n.id === id)?.y ?? NaN;
    expect(y('deriv_quotient')).toBeLessThan(y('alg_frac'));
    expect(y('alg_frac')).toBeLessThan(y('frac_add'));
    expect(y('frac_equiv')).toBeLessThan(y('frac_concept'));
    expect(y('frac_concept')).toBe(y('var_expr'));
    expect(layout.nodes).toHaveLength(sub.length);
  });

  it('creates one edge per prerequisite inside the subgraph', () => {
    const layout = layoutConceptMap(sub);
    expect(layout.edges).toContainEqual({ from: 'frac_add', to: 'alg_frac' });
    expect(layout.edges).toContainEqual({ from: 'var_expr', to: 'alg_frac' });
    expect(layout.edges).toHaveLength(5);
  });

  it('wraps wide layers into extra rows and keeps nodes inside the canvas', () => {
    const wide = [
      { id: 'top', prereqs: ['a', 'b', 'c', 'd', 'e'] },
      ...['a', 'b', 'c', 'd', 'e'].map((id) => ({ id, prereqs: [] })),
    ];
    const narrow = layoutConceptMap(wide, { maxPerRow: 2, nodeWidth: 100, gapX: 10, padding: 0 });
    expect(new Set(narrow.nodes.map((n) => n.row)).size).toBe(4);
    expect(narrow.width).toBe(210);
    for (const n of narrow.nodes) {
      expect(n.x - narrow.nodeWidth / 2).toBeGreaterThanOrEqual(0);
      expect(n.x + narrow.nodeWidth / 2).toBeLessThanOrEqual(narrow.width);
      expect(n.y + narrow.nodeHeight / 2).toBeLessThanOrEqual(narrow.height);
    }
    const roomy = layoutConceptMap(wide, { maxPerRow: 6 });
    expect(new Set(roomy.nodes.map((n) => n.row)).size).toBe(2);
  });

  it('handles an empty graph', () => {
    const layout = layoutConceptMap([]);
    expect(layout.nodes).toEqual([]);
    expect(layout.height).toBeGreaterThanOrEqual(0);
  });
});

describe('wrapLabel', () => {
  it('wraps on words and truncates extra lines', () => {
    expect(wrapLabel('Adding fractions', 10, 2)).toEqual(['Adding', 'fractions']);
    expect(wrapLabel('a b c', 10, 2)).toEqual(['a b c']);
    const out = wrapLabel('one two three four five six', 7, 2);
    expect(out).toHaveLength(2);
    expect(out[1]?.endsWith('…')).toBe(true);
  });
});

describe('wrapLabel never cuts a word', () => {
  it('keeps a long word whole on its own line and ends after a whole word', () => {
    expect(wrapLabel('Wahrscheinlichkeitsrechnung verstehen', 10, 3)).toEqual([
      'Wahrscheinlichkeitsrechnung',
      'verstehen',
    ]);
    expect(wrapLabel('one two three four five six', 7, 2)).toEqual(['one two', 'three…']);
  });
});

describe('statuses from the actual answers', () => {
  const conceptOf = (q: string) => q.split('#')[0];
  const ev = evidenceFromAnswers(
    [
      { ask: { questionId: 'a#1', lang: 'class' }, correct: true },
      { ask: { questionId: 'a#2', lang: 'class' }, correct: true },
      { ask: { questionId: 'b#1', lang: 'class' }, correct: false },
      { ask: { questionId: 'c#1', lang: 'class' }, correct: false },
      { ask: { questionId: 'c#1', lang: 'think' }, correct: true },
    ],
    conceptOf,
  );

  it('green when every answer was right, red when at least one was wrong, grey when not asked', () => {
    expect(statusOf(ev.get('a'))).toBe('correct');
    expect(statusOf(ev.get('b'))).toBe('wrong');
    expect(statusOf(ev.get('c'))).toBe('wrong');
    expect(statusOf(ev.get('d'))).toBe('untested');
  });

  it('adds the language badge only for wrong in class and right in think on the same question', () => {
    expect(ev.get('c')?.languageBadge).toBe(true);
    expect(ev.get('b')?.languageBadge).toBe(false);
    expect(ev.get('a')?.languageBadge).toBe(false);
  });
});
