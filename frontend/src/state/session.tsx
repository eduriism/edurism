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
import {
  ContentContext,
  packKey,
  useContent,
  useContentApi,
  type ContentState,
} from '../content/ContentProvider';
import { priorFor } from '../content/session';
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
   * Question/entry ids with a cached machine translation in the think language (F8). The engine
   * may ask these in the think language. Before the first question is shown it grows as each
   * translation arrives; after that it only grows together with an answer (see `answer`), so the
   * question on screen never changes and the recorded answers always replay.
   */
  translatedIds?: string[];
  /** True once the first diagnosis question was shown (`beginDiagnosis`). */
  diagnosisStarted?: boolean;
  /** The problem the learner typed on the start screen, in their own words (this tab only). */
  problemText?: string | null;
  /**
   * v3: where the diagnosis starts (intake's placement, confirmed by the learner) and the
   * prerequisites intake suspects. The session pack is rebuilt from it after a reload.
   */
  start?: SessionStartState | null;
}

export interface SessionStartState {
  concept: string;
  suspects: string[];
}

/** Translation prefetch still running before the diagnosis: `done` of `total` ids settled. */
export interface PrepareProgress {
  done: number;
  total: number;
}

export interface SessionApi {
  state: SessionState;
  /** engine.next(); null when the engine stopped (or content/entry isn't ready yet). */
  currentAsk: Ask | null;
  /**
   * Non-null while think-language translations are still on their way and no diagnosis question
   * was shown yet. The diagnosis page may wait for them for a few seconds (never longer).
   */
  preparing: PrepareProgress | null;
  /** Marks the first question as shown: from now on the question set only changes with answers. */
  beginDiagnosis: () => void;
  setLanguages(think: string, cls: string): void;
  /** Keeps the learner's own description of the problem (null clears it). */
  setProblem(text: string | null): void;
  /** Resets the answers and creates the engine. */
  chooseEntry(entryId: string): void;
  /**
   * v3: builds the session pack for `start` (bank files are fetched) and starts a run on its
   * entry exercise. Resolves false when the concept has no exercises.
   */
  chooseStart(start: SessionStartState): Promise<boolean>;
  /** Feeds the engine; sets `diagnosis` when it stops. Ignored if `ask` isn't the current ask. */
  answer(ask: Ask, raw: string, correct: boolean): void;
  setReflection(v: string): void;
  advanceRepair(): void;
  reset(): void;
}

export const DEFAULT_CLASS_LANG = 'de';
export const DEFAULT_SEED = 2026;
const STORAGE_KEY = 'edurism.session.v2';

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
      outcome: z.enum(['concept', 'language', 'none', 'unknown']),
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
  diagnosisStarted: z.boolean().optional(),
  problemText: z.string().nullable().optional(),
  start: z
    .object({ concept: z.string(), suspects: z.array(z.string()) })
    .nullable()
    .optional(),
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
    const prior = s.start ? priorFor(s.start.suspects, content) : undefined;
    const engine = createEngine(content, {
      entryId: s.entryId,
      thinkLang,
      classLang: s.classLang,
      seed: s.seed,
      ...(prior ? { prior } : {}),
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

/** Once true, `translatedIds` only changes together with an answer. */
const questionShown = (s: SessionState) =>
  s.diagnosisStarted === true || s.answers.length > 0 || s.diagnosis !== null;

/** Ids to translate for this state that already have a translation in the cache (no network). */
function cachedTranslatedIds(content: Content | null, s: SessionState): string[] {
  if (content === null || !translator.enabled || s.thinkLang === null) return [];
  const lang = s.thinkLang;
  return idsToTranslate(content, s.entryId, lang, s.classLang).filter(
    (id) => translator.cached(id, lang) !== null,
  );
}

/** `prev` plus the ids of `more` that are not in it yet (never removes an id). */
function union(prev: readonly string[], more: readonly string[]): string[] {
  const seen = new Set(prev);
  return [...prev, ...more.filter((id) => !seen.has(id))];
}

// --- reducer -----------------------------------------------------------------------

type Action =
  | { type: 'setLanguages'; think: string; cls: string }
  | { type: 'setProblem'; text: string | null }
  | {
      type: 'chooseEntry';
      entryId: string;
      diagnosis: Diagnosis | null;
      translatedIds: string[];
      start?: SessionStartState | null;
    }
  | { type: 'answer'; record: AnswerRecord; diagnosis: Diagnosis | null; translatedIds: string[] }
  | { type: 'setReflection'; value: string }
  | { type: 'advanceRepair' }
  | { type: 'addTranslated'; ids: string[] }
  | { type: 'beginDiagnosis' }
  | { type: 'reset' };

const freshRun = {
  answers: [],
  diagnosis: null,
  reflection: null,
  repairStep: 0,
  translatedIds: [],
  diagnosisStarted: false,
} satisfies Partial<SessionState>;

function reducer(s: SessionState, action: Action): SessionState {
  switch (action.type) {
    case 'setLanguages': {
      if (s.thinkLang === action.think && s.classLang === action.cls) return s;
      // Changing languages invalidates a run in progress.
      return { ...s, ...freshRun, thinkLang: action.think, classLang: action.cls };
    }
    case 'setProblem':
      return s.problemText === action.text ? s : { ...s, problemText: action.text };
    case 'chooseEntry':
      return {
        ...s,
        ...freshRun,
        entryId: action.entryId,
        diagnosis: action.diagnosis,
        translatedIds: action.translatedIds,
        start: action.start ?? null,
      };
    case 'answer':
      return {
        ...s,
        answers: [...s.answers, action.record],
        diagnosis: action.diagnosis,
        translatedIds: action.translatedIds,
      };
    case 'setReflection':
      return { ...s, reflection: action.value };
    case 'advanceRepair':
      return { ...s, repairStep: s.repairStep + 1 };
    case 'addTranslated': {
      // Once a question is on screen, a new action could change the engine's pick under the
      // learner (and drop their submit as stale). Later arrivals join with the next answer.
      if (questionShown(s)) return s;
      const prev = s.translatedIds ?? [];
      const next = union(prev, action.ids);
      return next.length === prev.length ? s : { ...s, translatedIds: next };
    }
    case 'beginDiagnosis':
      return s.diagnosisStarted === true ? s : { ...s, diagnosisStarted: true };
    case 'reset':
      return initialState();
  }
}

// --- provider ----------------------------------------------------------------------

const SessionContext = createContext<SessionApi | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const rawContent = useContent();
  const contentApi = useContentApi();
  const [state, dispatch] = useReducer(reducer, undefined, loadState);

  // v3: the pages read the session's pack. Until it is built (e.g. after a reload) they wait.
  const wantedKey =
    state.start && contentApi.graph.status === 'ready'
      ? packKey({ concept: state.start.concept, seed: state.seed, classLang: state.classLang })
      : null;
  const contentState: ContentState =
    wantedKey !== null && contentApi.key !== wantedKey ? { status: 'loading' } : rawContent;
  const content = contentState.status === 'ready' ? contentState.index.content : null;

  // Latest values for the callbacks, so their identity stays stable.
  const latest = useRef({ state, content });
  useEffect(() => {
    latest.current = { state, content };
  }, [state, content]);

  useEffect(() => {
    saveState(state);
  }, [state]);

  const { openSession } = contentApi;
  const startConcept = state.start?.concept ?? null;
  useEffect(() => {
    if (wantedKey === null || contentApi.key === wantedKey || startConcept === null) return;
    const { seed, classLang } = latest.current.state;
    void openSession({ concept: startConcept, seed, classLang }).then((index) => {
      if (index === null) dispatch({ type: 'reset' }); // no longer covered: start again
    });
  }, [wantedKey, contentApi.key, startConcept, openSession]);

  // F8: after onboarding, fetch machine translations for an unprepared think language
  // (POST /translate, cached). Each one is added as soon as it arrives, not after the slowest.
  // Never started once a diagnosis question was shown; errors are quiet (class language).
  const shown = questionShown(state);
  const { entryId, thinkLang, classLang } = state;
  // Bumped whenever a prefetched id settles (also on failure), so `preparing` is recomputed.
  const [settledCount, bumpSettled] = useReducer((n: number) => n + 1, 0);
  useEffect(() => {
    if (content === null || shown || !translator.enabled || thinkLang === null) return;
    const ids = idsToTranslate(content, entryId, thinkLang, classLang);
    if (ids.length === 0) return;
    let cancelled = false;
    void translator.prefetch(ids, thinkLang, (id, t) => {
      if (cancelled) return;
      if (t !== null) dispatch({ type: 'addTranslated', ids: [id] });
      bumpSettled();
    });
    return () => {
      cancelled = true;
    };
  }, [content, entryId, thinkLang, classLang, shown]);

  const preparing = useMemo<PrepareProgress | null>(() => {
    if (settledCount < 0 || content === null || shown) return null; // settledCount: see above
    if (!translator.enabled || thinkLang === null) return null;
    const ids = idsToTranslate(content, entryId, thinkLang, classLang);
    const done = ids.filter((id) => translator.settled(id, thinkLang)).length;
    return done < ids.length ? { done, total: ids.length } : null;
  }, [content, shown, entryId, thinkLang, classLang, settledCount]);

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

  const setProblem = useCallback(
    (text: string | null) => {
      send({ type: 'setProblem', text });
    },
    [send],
  );

  const chooseEntry = useCallback(
    (entryId: string) => {
      const { state: s, content: c } = latest.current;
      // Translations already in the cache (e.g. the same entry again) count from the start.
      const translatedIds = cachedTranslatedIds(c, { ...s, entryId });
      const fresh = buildEngine(c, { ...s, ...freshRun, entryId, translatedIds });
      send({
        type: 'chooseEntry',
        entryId,
        diagnosis: fresh?.done() ? fresh.result() : null,
        translatedIds,
      });
    },
    [send],
  );

  const chooseStart = useCallback(
    async (start: SessionStartState): Promise<boolean> => {
      const s0 = latest.current.state;
      const index = await openSession({
        concept: start.concept,
        seed: s0.seed,
        classLang: s0.classLang,
      });
      const entry = index?.content.entries[0];
      if (!index || !entry) return false;
      const s = latest.current.state;
      const c = index.content;
      const next = { ...s, ...freshRun, entryId: entry.id, start };
      const translatedIds = cachedTranslatedIds(c, next);
      const fresh = buildEngine(c, { ...next, translatedIds });
      send({
        type: 'chooseEntry',
        entryId: entry.id,
        diagnosis: fresh?.done() ? fresh.result() : null,
        translatedIds,
        start,
      });
      latest.current = { ...latest.current, content: c };
      return true;
    },
    [send, openSession],
  );

  const answer = useCallback(
    (ask: Ask, raw: string, correct: boolean) => {
      const { state: s, content: c } = latest.current;
      const e = buildEngine(c, s);
      const expected = e?.next() ?? null;
      if (e === null || expected === null || !sameAsk(expected, ask)) return; // stale or double submit
      const record: AnswerRecord = { ask: { ...ask }, raw, correct };
      // Translations that arrived while this question was on screen join now, between two
      // questions: only ever added, and only if every recorded answer still replays with them
      // (otherwise the run keeps its set). Cache lookups only, no network.
      const prev = s.translatedIds ?? [];
      const merged = union(prev, cachedTranslatedIds(c, s));
      const grown =
        merged.length > prev.length
          ? buildEngine(c, { ...s, translatedIds: merged, answers: [...s.answers, record] })
          : null;
      if (grown === null) e.answer(ask, correct);
      const after = grown ?? e;
      send({
        type: 'answer',
        record,
        diagnosis: after.done() ? after.result() : null,
        translatedIds: grown === null ? prev : merged,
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
  const beginDiagnosis = useCallback(() => {
    send({ type: 'beginDiagnosis' });
  }, [send]);

  const api = useMemo<SessionApi>(
    () => ({
      state,
      currentAsk,
      preparing,
      beginDiagnosis,
      setLanguages,
      setProblem,
      chooseEntry,
      chooseStart,
      answer,
      setReflection,
      advanceRepair,
      reset,
    }),
    [
      chooseStart,
      state,
      currentAsk,
      preparing,
      beginDiagnosis,
      setLanguages,
      setProblem,
      chooseEntry,
      answer,
      setReflection,
      advanceRepair,
      reset,
    ],
  );

  return (
    <ContentContext.Provider value={contentState}>
      <SessionContext.Provider value={api}>{children}</SessionContext.Provider>
    </ContentContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components -- the hook belongs with its provider
export function useSession(): SessionApi {
  const ctx = useContext(SessionContext);
  if (ctx === null) throw new Error('useSession must be used inside <SessionProvider>');
  return ctx;
}
