// F8 integration: prefetch after onboarding feeds the engine, and Arabic text renders RTL
// with LTR math and an "auto-translated" label. The network is a fake translator.
import { act, render, renderHook, screen, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import fixture from '../content/fixture/content.json';
import { parseContent } from '../content/load';
import { createEngine } from '../engine';
import { I18nProvider } from '../i18n/I18nProvider';
import Diagnosis from '../pages/Diagnosis';
import { SessionProvider, useSession, type SessionState } from '../state/session';
import type { Translation, Translator } from './translate';

const index = parseContent(fixture);
const arabic = (id: string): Translation => ({
  questionId: id,
  lang: 'ar',
  text: `احسب المساحة: $6 \\cdot 4$ (${id})`,
  keyTerms: [],
  status: 'machine',
});

const fake = vi.hoisted(() => ({
  store: new Map<string, Translation>(),
  prefetchCalls: [] as { ids: readonly string[]; lang: string }[],
}));

vi.mock('./translate', () => {
  const t: Translator = {
    enabled: true,
    cached: (id, lang) => fake.store.get(`${lang}:${id}`) ?? null,
    translate: () => Promise.resolve(null),
    prefetch: (ids, lang) => {
      fake.prefetchCalls.push({ ids, lang });
      for (const id of ids) fake.store.set(`${lang}:${id}`, arabic(id));
      return Promise.resolve([...ids]);
    },
  };
  return { translator: t };
});

vi.mock('../content/ContentProvider', () => ({
  useContent: () => ({ status: 'ready', index }),
}));

beforeEach(() => {
  window.sessionStorage.clear();
  fake.store.clear();
  fake.prefetchCalls.length = 0;
});

const wrapper = ({ children }: { children: ReactNode }) => (
  <SessionProvider>{children}</SessionProvider>
);

describe('translation prefetch', () => {
  it('prefetches an unprepared think language after onboarding and freezes it', async () => {
    const { result } = renderHook(() => useSession(), { wrapper });
    act(() => {
      result.current.setLanguages('ar', 'de');
    });
    act(() => {
      result.current.chooseEntry('entry_rectangle');
    });
    await waitFor(() => {
      expect(result.current.state.translatedIds).toEqual([
        'entry_rectangle',
        'area_rect_1',
        'area_rect_word_1',
        'area_rect_word_2',
      ]);
    });
    expect(fake.prefetchCalls.at(-1)?.lang).toBe('ar');

    // The engine can now offer "think" asks for those questions.
    const ask = result.current.currentAsk;
    if (ask === null) throw new Error('no ask');
    const calls = fake.prefetchCalls.length;
    act(() => {
      result.current.answer(ask, 'x', false);
    });
    // No translation requests once the diagnosis started.
    expect(fake.prefetchCalls.length).toBe(calls);
  });

  it('does not prefetch for a prepared think language', async () => {
    const { result } = renderHook(() => useSession(), { wrapper });
    act(() => {
      result.current.setLanguages('tr', 'de');
    });
    act(() => {
      result.current.chooseEntry('entry_rectangle');
    });
    await act(() => Promise.resolve());
    expect(fake.prefetchCalls).toEqual([]);
    expect(result.current.state.translatedIds ?? []).toEqual([]);
  });
});

describe('RTL with ar', () => {
  it('shows an Arabic think question right-to-left with left-to-right math', () => {
    const translatedIds = ['area_rect_1', 'area_rect_word_1', 'area_rect_word_2'];
    for (const id of translatedIds) fake.store.set(`ar:${id}`, arabic(id));
    const has = new Set(translatedIds);
    const engine = createEngine(index.content, {
      entryId: 'entry_rectangle',
      thinkLang: 'ar',
      classLang: 'de',
      seed: 2026,
      hasText: (id, lang) =>
        (index.questions.get(id)?.text[lang] ?? '') !== '' || (lang === 'ar' && has.has(id)),
    });
    // Answer until the engine asks in the think language.
    const answers: SessionState['answers'] = [];
    for (let ask = engine.next(); ask !== null && ask.lang !== 'think'; ask = engine.next()) {
      engine.answer(ask, false);
      answers.push({ ask, raw: 'x', correct: false });
    }
    expect(engine.next()?.lang).toBe('think');
    const state: SessionState = {
      thinkLang: 'ar',
      classLang: 'de',
      entryId: 'entry_rectangle',
      seed: 2026,
      answers,
      diagnosis: null,
      reflection: null,
      repairStep: 0,
      translatedIds,
    };
    window.sessionStorage.setItem('edurism.session.v1', JSON.stringify(state));

    render(
      <MemoryRouter>
        <I18nProvider lang="en">
          <SessionProvider>
            <Diagnosis />
          </SessionProvider>
        </I18nProvider>
      </MemoryRouter>,
    );
    const question = screen.getByRole('heading', { level: 2 });
    expect(question).toHaveAttribute('lang', 'ar');
    expect(question).toHaveAttribute('dir', 'rtl');
    expect(question.textContent).toContain('احسب المساحة');
    const math = question.querySelector('.math');
    expect(math).toHaveAttribute('dir', 'ltr');
    expect(screen.getByText(/auto-translated/)).toBeInTheDocument();
  });
});
