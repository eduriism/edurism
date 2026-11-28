// Demo mode for the pitch and the backup video (BUILD_PLAN F9).
//
// Open the app with `?demo=1`: the run uses seed 2026 and the think/class languages are
// pre-filled (English / German) on /start, so a demo with any of the covered topics
// (v2: entry_cond_prob, entry_linear_eq, entry_area_rect) clicks through fast and the same
// way every time. The flag is kept in
// sessionStorage, so it survives route changes and reloads in this tab (it holds only
// "1", no personal data). `?demo=0` switches it off again.

export const DEMO_SEED = 2026;
/** Think language for the demo: English is the source language of every item. */
export const DEMO_THINK_LANG = 'en';
export const DEMO_CLASS_LANG = 'de';

const STORAGE_KEY = 'edurism.demo.v1';

function currentSearch(): string {
  return typeof window === 'undefined' ? '' : window.location.search;
}

/**
 * True if demo mode is on. `?demo=1` turns it on and `?demo=0` turns it off for this
 * tab; without the parameter the stored flag decides.
 */
export function isDemoMode(search: string = currentSearch()): boolean {
  const param = new URLSearchParams(search).get('demo');
  try {
    if (param === '1') window.sessionStorage.setItem(STORAGE_KEY, '1');
    else if (param === '0') window.sessionStorage.removeItem(STORAGE_KEY);
    else return window.sessionStorage.getItem(STORAGE_KEY) === '1';
  } catch {
    // Storage blocked: demo mode then lasts only while the parameter is in the URL.
  }
  return param === '1';
}

interface DemoFields {
  thinkLang: string | null;
  classLang: string;
  seed: number;
  answers: readonly unknown[];
}

/**
 * Applies the demo defaults to a session state; returns it unchanged outside demo mode.
 * Languages are only filled in while no think language is chosen, and the seed is only
 * set before the first answer, so a run in progress is never changed.
 */
export function withDemoDefaults<S extends DemoFields>(state: S, demo: boolean = isDemoMode()): S {
  if (!demo) return state;
  const langs =
    state.thinkLang === null ? { thinkLang: DEMO_THINK_LANG, classLang: DEMO_CLASS_LANG } : {};
  const seed = state.answers.length === 0 ? { seed: DEMO_SEED } : {};
  return { ...state, ...langs, ...seed };
}
