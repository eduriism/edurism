import { act, render, renderHook, screen } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
// The real v2 content pack.
import fixture from '../../../content/content.json';
import type { ContentState } from '../content/ContentProvider';
import { parseContent } from '../content/load';
import { I18nProvider } from '../i18n/I18nProvider';
import { SessionProvider, useSession } from '../state/session';
import type { Ask } from '../engine';
import { DemoBadge } from './DemoBadge';
import { DEMO_CLASS_LANG, DEMO_SEED, DEMO_THINK_LANG, isDemoMode, withDemoDefaults } from './demo';

const contentState: { current: ContentState } = {
  current: { status: 'ready', index: parseContent(fixture) },
};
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
  <I18nProvider lang="en">
    <SessionProvider>{children}</SessionProvider>
  </I18nProvider>
);
const setup = () => renderHook(() => useSession(), { wrapper });

function setUrl(search: string): void {
  window.history.replaceState(null, '', `/${search}`);
}

const conceptOf = new Map(fixture.questions.map((q) => [q.id, q.concept]));

/** Plays a scripted learner until the engine stops. */
function play(result: { current: ReturnType<typeof useSession> }, correct: (ask: Ask) => boolean) {
  for (let i = 0; i < 20 && result.current.currentAsk !== null; i++) {
    const ask = result.current.currentAsk;
    act(() => {
      result.current.answer(ask, 'x', correct(ask));
    });
  }
}

const blank = { thinkLang: null, classLang: 'de', seed: 7, answers: [] as unknown[] };

beforeEach(() => {
  window.sessionStorage.clear();
  setUrl('');
});
afterEach(() => {
  setUrl('');
});

describe('isDemoMode', () => {
  it('is off without the parameter', () => {
    expect(isDemoMode('')).toBe(false);
    expect(isDemoMode('?engine=mock')).toBe(false);
  });

  it('turns on with ?demo=1 and stays on for the tab', () => {
    expect(isDemoMode('?demo=1')).toBe(true);
    expect(isDemoMode('')).toBe(true);
    expect(isDemoMode('?foo=bar')).toBe(true);
  });

  it('turns off with ?demo=0', () => {
    isDemoMode('?demo=1');
    expect(isDemoMode('?demo=0')).toBe(false);
    expect(isDemoMode('')).toBe(false);
  });
});

describe('withDemoDefaults', () => {
  it('changes nothing outside demo mode', () => {
    expect(withDemoDefaults(blank, false)).toBe(blank);
  });

  it('pins the seed and pre-fills the languages', () => {
    expect(withDemoDefaults(blank, true)).toEqual({
      thinkLang: DEMO_THINK_LANG,
      classLang: DEMO_CLASS_LANG,
      seed: DEMO_SEED,
      answers: [],
    });
  });

  it('keeps languages the learner chose and never touches a run in progress', () => {
    const chosen = { thinkLang: 'tr', classLang: 'es', seed: 7, answers: [{}] };
    expect(withDemoDefaults(chosen, true)).toEqual(chosen);
  });
});

describe('SessionProvider with ?demo=1', () => {
  it('starts with seed 2026 and the demo languages', () => {
    setUrl('?demo=1');
    const { result } = setup();
    expect(result.current.state.seed).toBe(2026);
    expect(result.current.state.thinkLang).toBe('en');
    expect(result.current.state.classLang).toBe('de');
  });

  it('keeps demo mode after the URL loses the parameter (route change) and on reset', () => {
    setUrl('?demo=1');
    setup().unmount();
    window.history.replaceState(null, '', '/exercise');
    const { result } = setup();
    expect(result.current.state.thinkLang).toBe('en');
    act(() => {
      result.current.setLanguages('tr', 'de');
    });
    act(() => {
      result.current.reset();
    });
    expect(result.current.state.thinkLang).toBe('en');
    expect(result.current.state.seed).toBe(2026);
  });

  it('runs the linear-equations flow to its gap (x + p = q)', () => {
    setUrl('?demo=1');
    const { result } = setup();
    act(() => {
      result.current.chooseEntry('entry_linear_eq');
    });
    // The gap and everything that builds on it is wrong; the rest is right.
    const gap = new Set(['ccss_6_ee_b_7', 'ccss_7_ee_b_4_a', 'ccss_8_ee_c_7_b']);
    play(result, (ask) => !gap.has(conceptOf.get(ask.questionId) ?? ''));
    expect(result.current.state.diagnosis?.outcome).toBe('concept');
    expect(result.current.state.diagnosis?.root).toBe('ccss_6_ee_b_7');
  });

  it('runs the area flow to a language barrier', () => {
    setUrl('?demo=1');
    const { result } = setup();
    act(() => {
      result.current.chooseEntry('entry_area_rect');
    });
    play(result, (ask) => ask.lang === 'think');
    expect(result.current.state.diagnosis?.outcome).toBe('language');
    expect(result.current.state.diagnosis?.languageBarrier).toBe(true);
  });
});

describe('SessionProvider without ?demo=1', () => {
  it('changes nothing', () => {
    const { result } = setup();
    expect(result.current.state.thinkLang).toBeNull();
    expect(result.current.state.classLang).toBe('de');
    expect(result.current.state.seed).toBe(2026);
    expect(window.sessionStorage.getItem('edurism.demo.v1')).toBeNull();
  });
});

describe('DemoBadge', () => {
  it('shows the label only in demo mode', () => {
    const { unmount } = render(<DemoBadge />, { wrapper });
    expect(screen.queryByText('Demo mode')).toBeNull();
    unmount();
    setUrl('?demo=1');
    render(<DemoBadge />, { wrapper });
    expect(screen.getByText('Demo mode')).toBeInTheDocument();
  });
});
