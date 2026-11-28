// Session state for one learner run. Lives in memory and in sessionStorage only:
// no personal data, no accounts. The engine is not stored; it is rebuilt from the
// state by replaying the answers into a fresh engine with the same seed.
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useReducer,
  useRef,
  type ReactNode,
} from 'react';
import { z } from 'zod';
import { useContent } from '../content/ContentProvider';
import type { Content } from '../content/types';
import { createEngine, type Ask, type Diagnosis, type Engine } from '../engine';
import { withDemoDefaults } from '../demo/demo';
import { idsToTranslate } from '../api/prefetch';
import { translator } from '../api/translate';

export interface AnswerRecord {
  ask: Ask;
  raw: string;
  correct: boolean;
}

export interface SessionState {
  thinkLang: string | null;
  classLang: string; // default 'de'
  entryId: string | null;
  seed: number; // default 2026
  answers: AnswerRecord[];
  diagnosis: Diagnosis | null;
  reflection: string | null; // concept id or 'not_sure'
  repairStep: number;
  /**
   * Question/entry ids with a cached machine translation in the think language (F8).
   * Only updated before the first answer, so replaying the answers stays deterministic.
   */
  translatedIds?: string[];
}

export interface SessionApi {
  state: SessionState;
  /** engine.next(); null when the engine stopped (or content/entry isn't ready yet). */
  currentAsk: Ask | null;
  setLanguages(think: string, cls: string): void;
  /** Resets the answers and creates the engine. */
  chooseEntry(entryId: string): void;
  /** Feeds the engine; sets `diagnosis` when it stops. Ignored if `ask` isn't the current ask. */
  answer(ask: Ask, raw: string, correct: boolean): void;
  setReflection(v: string): void;
  advanceRepair(): void;
  reset(): void;
}

export const DEFAULT_CLASS_LANG = 'de';
export const DEFAULT_SEED = 2026;
const STORAGE_KEY = 'edurism.session.v1';

function initialState(): SessionState {
  // `?demo=1` pre-fills the languages and pins the seed (src/demo/demo.ts).
  return withDemoDefaults({
    thinkLang: null,
    classLang: DEFAULT_CLASS_LANG,
    entryId: null,
    seed: DEFAULT_SEED,
    answers: [],
    diagnosis: null,
    reflection: null,
    repairStep: 0,
  });
}

// --- persistence ---------------------------------------------------------------

const askSchema = z.object({ questionId: z.string(), lang: z.enum(['class', 'think']) });
const stateSchema: z.ZodType<SessionState> = z.object({
  thinkLang: z.string().nullable(),
  classLang: z.string(),
  entryId: z.string().nullable(),
  seed: z.number().int(),
  answers: z.array(z.object({ ask: askSchema, raw: z.string(), correct: z.boolean() })),
  diagnosis: z
    .object({
      outcome: z.enum(['concept', 'language', 'none']),
      root: z.string().nullable(),
      languageBarrier: z.boolean(),
      confidence: z.number(),
      pLanguageBarrier: z.number(),
      mastered: z.array(z.string()),
      blockingTermIds: z.array(z.string()),
      questionsAsked: z.number().int(),
    })
    .nullable(),
  reflection: z.string().nullable(),
  repairStep: z.number().int().min(0),
  translatedIds: z.array(z.string()).optional(),
});

function loadState(): SessionState {
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    if (raw === null) return initialState();
    const parsed = stateSchema.safeParse(JSON.parse(raw));
    return parsed.success ? withDemoDefaults(parsed.data) : initialState();
  } catch {
    return initialState();
  }
}

function saveState(state: SessionState): void {
  try {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Storage blocked or full: the session still works in memory.
  }
}

// --- engine ----------------------------------------------------------------------

/** Fresh engine for the state, with the recorded answers replayed. Null if not ready. */
function buildEngine(content: Content | null, s: SessionState, answers = s.answers): Engine | null {
  if (content === null || s.entryId === null) return null;
  try {
    const thinkLang = s.thinkLang ?? s.classLang;
    const questions = new Map(content.questions.map((q) => [q.id, q]));
    const translated = new Set(s.translatedIds ?? []);
    const engine = createEngine(content, {
      entryId: s.entryId,
      thinkLang,
      classLang: s.classLang,
      seed: s.seed,
      // Prepared text, plus think-language translations fetched before the first answer.
      hasText: (id, lang) =>
        (questions.get(id)?.text[lang] ?? '') !== '' || (lang === thinkLang && translated.has(id)),
    });
    for (const a of answers) engine.answer(a.ask, a.correct);
    return engine;
  } catch {
    // Unknown entry or stored answers that no longer fit the content.
    return null;
  }
}

const sameAsk = (a: Ask, b: Ask) => a.questionId === b.questionId && a.lang === b.lang;

// --- reducer -----------------------------------------------------------------------

type Action =
  | { type: 'setLanguages'; think: string; cls: string }
  | { type: 'chooseEntry'; entryId: string; diagnosis: Diagnosis | null }
  | { type: 'answer'; record: AnswerRecord; diagnosis: Diagnosis | null }
  | { type: 'setReflection'; value: string }
  | { type: 'advanceRepair' }
  | { type: 'setTranslated'; ids: string[] }
  | { type: 'reset' };

const freshRun = {
  answers: [],
  diagnosis: null,
  reflection: null,
  repairStep: 0,
  translatedIds: [],
} satisfies Partial<SessionState>;

function reducer(s: SessionState, action: Action): SessionState {
  switch (action.type) {
    case 'setLanguages': {
      if (s.thinkLang === action.think && s.classLang === action.cls) return s;
      // Changing languages invalidates a run in progress.
      return { ...s, ...freshRun, thinkLang: action.think, classLang: action.cls };
    }
    case 'chooseEntry':
      return { ...s, ...freshRun, entryId: action.entryId, diagnosis: action.diagnosis };
    case 'answer':
      return { ...s, answers: [...s.answers, action.record], diagnosis: action.diagnosis };
    case 'setReflection':
      return { ...s, reflection: action.value };
    case 'advanceRepair':
      return { ...s, repairStep: s.repairStep + 1 };
    case 'setTranslated': {
      // Frozen once the diagnosis started: the engine's actions must not change mid-run.
      if (s.answers.length > 0 || s.diagnosis !== null) return s;
      const prev = s.translatedIds ?? [];
      const same = action.ids.length === prev.length && action.ids.every((id, i) => prev[i] === id);
      return same ? s : { ...s, translatedIds: action.ids };
    }
    case 'reset':
      return initialState();
  }
}

// --- provider ----------------------------------------------------------------------

const SessionContext = createContext<SessionApi | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const contentState = useContent();
  const content = contentState.status === 'ready' ? contentState.index.content : null;
  const [state, dispatch] = useReducer(reducer, undefined, loadState);

  // Latest values for the callbacks, so their identity stays stable.
  const latest = useRef({ state, content });
  useEffect(() => {
    latest.current = { state, content };
  }, [state, content]);

  useEffect(() => {
    saveState(state);
  }, [state]);

  // F8: after onboarding, fetch machine translations for an unprepared think language
  // (POST /translate, cached). Never once the diagnosis started; errors are quiet.
  const started = state.answers.length > 0 || state.diagnosis !== null;
  const noTranslations = (state.translatedIds ?? []).length === 0;
  const { entryId, thinkLang, classLang } = state;
  useEffect(() => {
    if (content === null || started || !translator.enabled || thinkLang === null) return;
    const ids = idsToTranslate(content, entryId, thinkLang, classLang);
    if (ids.length === 0) return;
    let cancelled = false;
    void translator.prefetch(ids, thinkLang).then((done) => {
      if (!cancelled) dispatch({ type: 'setTranslated', ids: done });
    });
    return () => {
      cancelled = true;
    };
  }, [content, entryId, thinkLang, classLang, started, noTranslations]);

  const engine = useMemo(() => buildEngine(content, state), [content, state]);
  const currentAsk = engine?.next() ?? null;

  // Apply to `latest` immediately too, so a second call before the re-render
  // (e.g. a double submit) sees the new state.
  const send = useCallback((action: Action) => {
    latest.current = { ...latest.current, state: reducer(latest.current.state, action) };
    dispatch(action);
  }, []);

  const setLanguages = useCallback(
    (think: string, cls: string) => {
      send({ type: 'setLanguages', think, cls });
    },
    [send],
  );

  const chooseEntry = useCallback(
    (entryId: string) => {
      const { state: s, content: c } = latest.current;
      const fresh = buildEngine(c, { ...s, entryId }, []);
      send({ type: 'chooseEntry', entryId, diagnosis: fresh?.done() ? fresh.result() : null });
    },
    [send],
  );

  const answer = useCallback(
    (ask: Ask, raw: string, correct: boolean) => {
      const { state: s, content: c } = latest.current;
      const e = buildEngine(c, s);
      const expected = e?.next() ?? null;
      if (e === null || expected === null || !sameAsk(expected, ask)) return; // stale or double submit
      e.answer(ask, correct);
      send({
        type: 'answer',
        record: { ask: { ...ask }, raw, correct },
        diagnosis: e.done() ? e.result() : null,
      });
    },
    [send],
  );

  const setReflection = useCallback(
    (value: string) => {
      send({ type: 'setReflection', value });
    },
    [send],
  );
  const advanceRepair = useCallback(() => {
    send({ type: 'advanceRepair' });
  }, [send]);
  const reset = useCallback(() => {
    send({ type: 'reset' });
  }, [send]);

  const api = useMemo<SessionApi>(
    () => ({
      state,
      currentAsk,
      setLanguages,
      chooseEntry,
      answer,
      setReflection,
      advanceRepair,
      reset,
    }),
    [state, currentAsk, setLanguages, chooseEntry, answer, setReflection, advanceRepair, reset],
  );

  return <SessionContext.Provider value={api}>{children}</SessionContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components -- the hook belongs with its provider
export function useSession(): SessionApi {
  const ctx = useContext(SessionContext);
  if (ctx === null) throw new Error('useSession must be used inside <SessionProvider>');
  return ctx;
}
