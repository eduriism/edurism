import { describe, expect, it } from 'vitest';
import fixtureV2 from './fixture/content-v2.json';
import realContent from '../../../content/content.json';
import { parseContent } from './load';
import {
  coveredEntries,
  isMeaningfulQuery,
  normalize,
  searchTopics,
  topicInfo,
  wordMatch,
} from './topicSearch';
import type { Content } from './types';

const content: Content = parseContent(fixtureV2).content;
const first = (q: string) => searchTopics(content, q)[0]?.entry.id;

describe('normalize', () => {
  it('folds case, diacritics, Turkish İ/ı, ß and punctuation', () => {
    expect(normalize('İhtimal ÇOK zor')).toBe('ihtimal cok zor');
    expect(normalize('Kırık')).toBe('kirik');
    expect(normalize('Fußboden, Fläche!')).toBe('fussboden flache');
    expect(normalize('P(A|B)')).toBe('p a b');
    expect(normalize('Löse $\\frac{1}{2}x$')).toBe('lose 1 2 x');
  });
});

describe('wordMatch', () => {
  it('matches stems, compounds and small typos, not unrelated words', () => {
    expect(wordMatch('equations', 'equation')).toBeGreaterThan(0);
    expect(wordMatch('wahrscheinlichkeitsrechnung', 'wahrscheinlichkeit')).toBeGreaterThan(0);
    expect(wordMatch('probabilty', 'probability')).toBeGreaterThan(0);
    expect(wordMatch('problem', 'probability')).toBe(0);
  });
});

describe('searchTopics', () => {
  it('matches English words, phrases and symbols (from content.topics)', () => {
    expect(first('conditional probability')).toBe('entry_cond_prob');
    expect(first('P(A|B)')).toBe('entry_cond_prob');
    expect(first('I find solving equations really hard')).toBe('entry_linear_eq');
    expect(first('area of my garden')).toBe('entry_area_rect');
  });

  it('matches German, Turkish and Spanish synonyms (fallback list), including typos', () => {
    expect(first('Vierfeldertafel')).toBe('entry_cond_prob');
    expect(first('Gleichungen umstellen')).toBe('entry_linear_eq');
    expect(first('Flächeninhalt')).toBe('entry_area_rect');
    expect(first('İHTİMAL')).toBe('entry_cond_prob');
    expect(first('ecuacion lineal')).toBe('entry_linear_eq');
    expect(first('Rechtek')).toBe('entry_area_rect');
  });

  it('finds nothing for topics we do not cover', () => {
    expect(searchTopics(content, 'derivatives')).toEqual([]);
    expect(searchTopics(content, 'Integralrechnung')).toEqual([]);
    expect(searchTopics(content, 'fractions')).toEqual([]);
  });

  it('treats a query of only filler words as no search', () => {
    expect(isMeaningfulQuery('I find maths hard')).toBe(false);
    expect(isMeaningfulQuery('Mathe ist schwer')).toBe(false);
    expect(isMeaningfulQuery('area')).toBe(true);
  });

  it('uses content.topics aliases and titles first, with the fallback list added', () => {
    const custom: Content = {
      ...content,
      topics: [
        { entry_id: 'entry_area_rect', title: { en: 'Rooms' }, aliases: { en: ['zzwidget'] } },
      ],
    };
    const entry = custom.entries.find((e) => e.id === 'entry_area_rect');
    if (!entry) throw new Error('no entry');
    const info = topicInfo(custom, entry);
    expect(info.title.en).toBe('Rooms');
    expect(info.aliases.en).toContain('zzwidget');
    expect(info.aliases.de).toContain('Flächeninhalt');
    expect(searchTopics(custom, 'zzwidget')[0]?.entry.id).toBe('entry_area_rect');
    // The covered-topics list follows content.topics, then the other entries.
    expect(coveredEntries(custom).map((e) => e.id)[0]).toBe('entry_area_rect');
  });
});

describe('searchTopics on the real content pack', () => {
  const real: Content = parseContent(realContent).content;
  const best = (q: string) => searchTopics(real, q)[0]?.entry.id;

  it.each(['P(A|B)', 'P( A | B )', 'p(a|b)', 'Wahrscheinlichkeit'])(
    '%s → conditional probability',
    (q) => {
      expect(best(q)).toBe('entry_cond_prob');
    },
  );

  it.each(['I find maths hard', 'Mathe ist schwer', 'math', 'x', '?', 'help', 'matematik zor'])(
    '%s → no suggestion',
    (q) => {
      expect(searchTopics(real, q)).toEqual([]);
    },
  );
});
