// F8 integration: prefetch after onboarding feeds the engine, and Arabic text renders RTL
// with LTR math and an "auto-translated" label. The network is a fake translator.
import { act, render, renderHook, screen, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import fixture from '../content/fixture/content.json';
import { parseContent } from '../content/load';
import { createEngine } from '../engine';
import { I18nProvider } from '../i18n/I18nProvider';
import Diagnosis, { PREPARE_CAP_MS } from '../pages/Diagnosis';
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
  failed: new Set<string>(),
  prefetchCalls: [] as { ids: readonly string[]; lang: string }[],
  /** Per-id outcome (true = translated). Default: every id arrives right away. */
  outcome: null as null | ((id: string) => Promise<boolean>),
}));

vi.mock('./translate', () => {
  const t: Translator = {
    enabled: true,
    cached: (id, lang) => fake.store.get(`${lang}:${id}`) ?? null,
    settled: (id, lang) => fake.store.has(`${lang}:${id}`) || fake.failed.has(`${lang}:${id}`),
    setSourceTags: () => undefined,
    translate: () => Promise.resolve(null),
    prefetch: async (ids, lang, onEach) => {
      fake.prefetchCalls.push({ ids, lang });
      const results = await Promise.all(
        ids.map(async (id) => {
          const ok = fake.outcome ? await fake.outcome(id) : true;
          const translation = ok ? arabic(id) : null;
          if (translation) fake.store.set(`${lang}:${id}`, translation);
          else fake.failed.add(`${lang}:${id}`);
          onEach?.(id, translation);
          return translation;
        }),
      );
      return ids.filter((_, i) => results[i] !== null);
    },
  };
  return { translator: t };
});

/** A promise per id that the test settles by hand. */
function gates() {
  const open = new Map<string, (ok: boolean) => void>();
  const outcome = (id: string) =>
    new Promise<boolean>((resolve) => {
      open.set(id, resolve);
    });
  const settle = (id: string, ok: boolean) => {
    const resolve = open.get(id);
    if (!resolve) throw new Error(`${id} was not requested`);
    resolve(ok);
  };
  return { outcome, settle };
}

const RECT_IDS = ['entry_rectangle', 'area_rect_1', 'area_rect_word_1', 'area_rect_word_2'];

vi.mock('../content/ContentProvider', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../content/ContentProvider')>();
  const useContent = () => ({ status: 'ready', index });
  return {
    ...actual,
    useContent,
    // A static (v2) pack: no graph, no session packs.
    useContentApi: () => ({
      graph: { status: 'none' },
      pack: useContent(),
      key: null,
      openSession: () => Promise.resolve(null),
    }),
  };
});

beforeEach(() => {
  window.sessionStorage.clear();
  fake.store.clear();
  fake.failed.clear();
  fake.prefetchCalls.length = 0;
  fake.outcome = null;
});
afterEach(() => {
  vi.useRealTimers();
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
      expect(result.current.state.translatedIds).toEqual(RECT_IDS);
    });
    expect(result.current.preparing).toBeNull();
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

  it('adds translations as they arrive: a slow and a failing id do not block the others', async () => {
    const g = gates();
    fake.outcome = g.outcome;
    const { result } = renderHook(() => useSession(), { wrapper });
    act(() => {
      result.current.setLanguages('ar', 'de');
      result.current.chooseEntry('entry_rectangle');
    });
    await waitFor(() => {
      expect(fake.prefetchCalls).toHaveLength(1);
    });
    expect(result.current.preparing).toEqual({ done: 0, total: 4 });

    await act(async () => {
      g.settle('entry_rectangle', true);
      g.settle('area_rect_1', false); // e.g. 503
      g.settle('area_rect_word_2', true);
      await Promise.resolve();
    });
    // area_rect_word_1 is still on its way; the others are usable already.
    expect(result.current.state.translatedIds).toEqual(['entry_rectangle', 'area_rect_word_2']);
    expect(result.current.preparing).toEqual({ done: 3, total: 4 });

    await act(async () => {
      g.settle('area_rect_word_1', true);
      await Promise.resolve();
    });
    expect(result.current.state.translatedIds).toEqual([
      'entry_rectangle',
      'area_rect_word_2',
      'area_rect_word_1',
    ]);
    expect(result.current.preparing).toBeNull();
  });

  it('keeps the shown question fixed and adds late translations with the next answer', async () => {
    const g = gates();
    fake.outcome = g.outcome;
    const { result } = renderHook(() => useSession(), { wrapper });
    act(() => {
      result.current.setLanguages('ar', 'de');
      result.current.chooseEntry('entry_rectangle');
    });
    await waitFor(() => {
      expect(fake.prefetchCalls).toHaveLength(1);
    });
    await act(async () => {
      g.settle('entry_rectangle', true);
      await Promise.resolve();
    });
    act(() => {
      result.current.beginDiagnosis();
    });
    expect(result.current.preparing).toBeNull();
    const first = result.current.currentAsk;
    if (first === null) throw new Error('no ask');

    // Arrivals while the question is on screen don't change it.
    await act(async () => {
      for (const id of ['area_rect_1', 'area_rect_word_1', 'area_rect_word_2']) g.settle(id, true);
      await Promise.resolve();
    });
    expect(result.current.state.translatedIds).toEqual(['entry_rectangle']);
    expect(result.current.currentAsk).toEqual(first);

    // They join between two questions, and the recorded answer still counts.
    act(() => {
      result.current.answer(first, 'x', false);
    });
    expect(result.current.state.answers).toHaveLength(1);
    expect([...(result.current.state.translatedIds ?? [])].sort()).toEqual([...RECT_IDS].sort());
    // No new translation requests once the diagnosis started.
    expect(fake.prefetchCalls).toHaveLength(1);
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
    window.sessionStorage.setItem('edurism.session.v2', JSON.stringify(state));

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

describe('preparing the think language before the first question', () => {
  function renderDiagnosis() {
    const state: SessionState = {
      thinkLang: 'ar',
      classLang: 'de',
      entryId: 'entry_rectangle',
      seed: 2026,
      answers: [],
      diagnosis: null,
      reflection: null,
      repairStep: 0,
      translatedIds: [],
    };
    window.sessionStorage.setItem('edurism.session.v2', JSON.stringify(state));
    render(
      <MemoryRouter>
        <I18nProvider lang="en">
          <SessionProvider>
            <Diagnosis />
          </SessionProvider>
        </I18nProvider>
      </MemoryRouter>,
    );
  }
  const stored = () =>
    JSON.parse(window.sessionStorage.getItem('edurism.session.v2') ?? '{}') as SessionState;

  it('waits at most the cap, then starts with what arrived', async () => {
    vi.useFakeTimers();
    const g = gates();
    fake.outcome = g.outcome;
    renderDiagnosis();
    await act(async () => {
      await Promise.resolve();
      g.settle('entry_rectangle', true);
      g.settle('area_rect_1', false);
      await Promise.resolve();
    });
    expect(screen.getByRole('status')).toHaveTextContent(
      'Getting the questions ready in your language',
    );
    expect(screen.getByText('2 of 4 ready')).toBeInTheDocument();
    expect(screen.queryByRole('heading', { level: 2 })).toBeNull();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(PREPARE_CAP_MS - 1);
    });
    expect(screen.queryByRole('heading', { level: 2 })).toBeNull();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1);
    });
    // Two ids never arrived: the learner is not blocked any longer.
    expect(screen.getByRole('heading', { level: 2 })).toBeInTheDocument();
    expect(stored().diagnosisStarted).toBe(true);
    expect(stored().translatedIds).toEqual(['entry_rectangle']);
  });

  it('starts right away when the learner asks to', async () => {
    const g = gates();
    fake.outcome = g.outcome;
    renderDiagnosis();
    const start = await screen.findByRole('button', { name: 'Start now' });
    act(() => {
      start.click();
    });
    expect(screen.getByRole('heading', { level: 2 })).toBeInTheDocument();
    expect(stored().diagnosisStarted).toBe(true);
  });

  it('shows the first question as soon as every translation settled', async () => {
    renderDiagnosis(); // the default fake answers every id right away
    expect(await screen.findByRole('heading', { level: 2 })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Start now' })).toBeNull();
    expect(stored().translatedIds).toEqual(RECT_IDS);
  });
});
