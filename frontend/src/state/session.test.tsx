import { act, renderHook } from '@testing-library/react';
import type { ReactNode } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import fixture from '../content/fixture/content.json';
import { parseContent } from '../content/load';
import type { ContentState } from '../content/ContentProvider';
import { SessionProvider, useSession } from './session';

const contentState: { current: ContentState } = {
  current: { status: 'ready', index: parseContent(fixture) },
};

// These tests script their answers for the mock engine; pin it (the real engine is the default).
vi.mock('../engine', async () => ({ createEngine: (await import('../engine/mock')).createEngine }));

vi.mock('../content/ContentProvider', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../content/ContentProvider')>();
  const useContent = () => contentState.current;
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

const wrapper = ({ children }: { children: ReactNode }) => (
  <SessionProvider>{children}</SessionProvider>
);
const setup = () => renderHook(() => useSession(), { wrapper });

/** Answers every current ask with `correct` until the engine stops. */
function answerAll(result: { current: ReturnType<typeof useSession> }, correct: boolean): void {
  for (let i = 0; i < 20 && result.current.currentAsk !== null; i++) {
    const ask = result.current.currentAsk;
    act(() => {
      result.current.answer(ask, 'x', correct);
    });
  }
}

beforeEach(() => {
  window.sessionStorage.clear();
  contentState.current = { status: 'ready', index: parseContent(fixture) };
});

describe('SessionProvider', () => {
  it('starts with the defaults', () => {
    const { result } = setup();
    expect(result.current.state).toEqual({
      thinkLang: null,
      classLang: 'de',
      entryId: null,
      seed: 2026,
      answers: [],
      diagnosis: null,
      reflection: null,
      repairStep: 0,
    });
    expect(result.current.currentAsk).toBeNull();
  });

  it('runs the Leo flow to a frac_add diagnosis', () => {
    const { result } = setup();
    act(() => {
      result.current.setLanguages('en', 'de');
    });
    act(() => {
      result.current.chooseEntry('entry_derivative');
    });
    expect(result.current.currentAsk).not.toBeNull();
    answerAll(result, false);
    expect(result.current.currentAsk).toBeNull();
    // Three concepts, each asked in the class language and then in the think language.
    expect(result.current.state.answers).toHaveLength(6);
    expect(result.current.state.diagnosis?.outcome).toBe('concept');
    expect(result.current.state.diagnosis?.root).toBe('frac_add');
  });

  it('runs the rectangle flow to a language diagnosis', () => {
    const { result } = setup();
    act(() => {
      result.current.setLanguages('tr', 'de');
      result.current.chooseEntry('entry_rectangle');
    });
    // Wrong in the class language, right in the think language.
    for (let i = 0; i < 20 && result.current.currentAsk !== null; i++) {
      const ask = result.current.currentAsk;
      act(() => {
        result.current.answer(ask, 'x', ask.lang === 'think');
      });
    }
    expect(result.current.state.diagnosis?.outcome).toBe('language');
  });

  it('ignores a double submit of the same ask', () => {
    const { result } = setup();
    act(() => {
      result.current.setLanguages('en', 'de');
      result.current.chooseEntry('entry_derivative');
    });
    const ask = result.current.currentAsk;
    expect(ask).not.toBeNull();
    if (ask === null) return;
    act(() => {
      result.current.answer(ask, '2/7', false);
      result.current.answer(ask, '2/7', false);
    });
    expect(result.current.state.answers).toEqual([{ ask, raw: '2/7', correct: false }]);
  });

  it('handles reflection, repair steps, language change and reset', () => {
    const { result } = setup();
    act(() => {
      result.current.setLanguages('en', 'de');
      result.current.chooseEntry('entry_derivative');
    });
    answerAll(result, false);
    act(() => {
      result.current.setReflection('not_sure');
      result.current.advanceRepair();
      result.current.advanceRepair();
    });
    expect(result.current.state.reflection).toBe('not_sure');
    expect(result.current.state.repairStep).toBe(2);

    act(() => {
      result.current.chooseEntry('entry_derivative');
    });
    expect(result.current.state.answers).toEqual([]);
    expect(result.current.state.diagnosis).toBeNull();
    expect(result.current.state.repairStep).toBe(0);

    act(() => {
      result.current.reset();
    });
    expect(result.current.state.entryId).toBeNull();
    expect(result.current.state.thinkLang).toBeNull();
  });

  it('restores from sessionStorage and replays the answers into a fresh engine', () => {
    const first = setup();
    act(() => {
      first.result.current.setLanguages('en', 'de');
      first.result.current.chooseEntry('entry_derivative');
    });
    const firstAsk = first.result.current.currentAsk;
    if (firstAsk === null) throw new Error('expected an ask');
    act(() => {
      first.result.current.answer(firstAsk, '0', false);
    });
    const secondAsk = first.result.current.currentAsk;
    first.unmount();

    const second = setup();
    expect(second.result.current.state.answers).toHaveLength(1);
    expect(second.result.current.currentAsk).toEqual(secondAsk);
    answerAll(second.result, false);
    expect(second.result.current.state.diagnosis?.root).toBe('frac_add');
  });

  it('falls back to the defaults on corrupt storage', () => {
    window.sessionStorage.setItem('edurism.session.v2', '{"thinkLang": 5');
    const { result } = setup();
    expect(result.current.state.seed).toBe(2026);
  });

  it('has no current ask while content is loading', () => {
    contentState.current = { status: 'loading' };
    const { result } = setup();
    act(() => {
      result.current.chooseEntry('entry_derivative');
    });
    expect(result.current.state.entryId).toBe('entry_derivative');
    expect(result.current.currentAsk).toBeNull();
  });
});
