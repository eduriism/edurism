import { afterEach, describe, expect, it } from 'vitest';
import fixture from '../content/fixture/content.json';
import { parseContent } from '../content/load';
import { createEngine, ENGINE_STORAGE_KEY, isMockEngineSelected } from './index';

const content = parseContent(fixture).content;
const opts = { entryId: 'entry_derivative', thinkLang: 'en', classLang: 'de', seed: 2026 };
const REAL_FIRST = { questionId: 'alg_frac_1', lang: 'think' };
const MOCK_FIRST = { questionId: 'deriv_quotient_1', lang: 'class' };

afterEach(() => {
  window.history.replaceState({}, '', '/');
  window.sessionStorage.clear();
});

describe('engine selection', () => {
  it('uses the real engine by default', () => {
    expect(isMockEngineSelected()).toBe(false);
    // The real engine picks Leo's first question by information gain, not the mock script.
    expect(createEngine(content, opts).next()).toEqual(REAL_FIRST);
  });

  it('uses the mock engine with ?engine=mock and keeps it after the param is gone', () => {
    window.history.replaceState({}, '', '/?engine=mock');
    expect(createEngine(content, opts).next()).toEqual(MOCK_FIRST);
    expect(window.sessionStorage.getItem(ENGINE_STORAGE_KEY)).toBe('mock');

    window.history.replaceState({}, '', '/diagnosis'); // app links drop the param
    expect(isMockEngineSelected()).toBe(true);
    expect(createEngine(content, opts).next()).toEqual(MOCK_FIRST);
  });

  it('?engine=real switches back to the real engine', () => {
    window.history.replaceState({}, '', '/?engine=mock');
    expect(isMockEngineSelected()).toBe(true);
    window.history.replaceState({}, '', '/?engine=real');
    expect(createEngine(content, opts).next()).toEqual(REAL_FIRST);
    window.history.replaceState({}, '', '/');
    expect(isMockEngineSelected()).toBe(false);
    expect(window.sessionStorage.getItem(ENGINE_STORAGE_KEY)).toBeNull();
  });
});
