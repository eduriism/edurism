import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { CONTENT_URL, parseContent, type ContentIndex } from './load';
import { GRAPH_URL, isGraphJson, loadBankFile, parseGraph, type GraphIndex } from './graph';
import { selectConcepts, sessionContent } from './session';
import { sourceTags } from '../api/prefetch';
import { translator } from '../api/translate';

/** The content pack pages read: a static v2 pack, or the pack of the current session (v3). */
export type ContentState =
  | { status: 'loading' }
  | { status: 'ready'; index: ContentIndex }
  | { status: 'error'; error: Error };

/** The v3 concept graph. `none`: the app runs on a static v2 pack (tests, old builds). */
export type GraphState =
  | { status: 'loading' }
  | { status: 'ready'; index: GraphIndex }
  | { status: 'none' }
  | { status: 'error'; error: Error };

export interface SessionStart {
  concept: string;
  seed: number;
  classLang: string;
}

export const packKey = (s: SessionStart): string => `${s.concept}|${s.seed}|${s.classLang}`;

interface ContentApi {
  graph: GraphState;
  /** Static pack (v2) or the last session pack built (v3). */
  pack: ContentState;
  /** Key of the session pack in `pack` (v3), or null. */
  key: string | null;
  /** Builds (and activates) the session pack; null when the concept isn't covered. */
  openSession: (start: SessionStart) => Promise<ContentIndex | null>;
}

const EMPTY_PACK = parseContent({
  version: '3.0',
  concepts: [],
  questions: [],
  entries: [],
  repairs: [],
});

const ContentApiContext = createContext<ContentApi>({
  graph: { status: 'loading' },
  pack: { status: 'loading' },
  key: null,
  openSession: () => Promise.resolve(null),
});

/** What `useContent()` returns. SessionProvider overrides it with the session's pack. */
// eslint-disable-next-line react-refresh/only-export-components -- context belongs here
export const ContentContext = createContext<ContentState | null>(null);

const isPackJson = (raw: unknown): boolean =>
  typeof raw === 'object' && raw !== null && 'entries' in raw;

const asError = (e: unknown) => (e instanceof Error ? e : new Error(String(e)));

export function ContentProvider({ children }: { children: ReactNode }) {
  const [graph, setGraph] = useState<GraphState>({ status: 'loading' });
  const [pack, setPack] = useState<ContentState>({ status: 'loading' });
  const [key, setKey] = useState<string | null>(null);
  const graphRef = useRef<GraphIndex | null>(null);
  const pending = useRef(new Map<string, Promise<ContentIndex | null>>());

  useEffect(() => {
    const run = { cancelled: false };
    const activate = (index: ContentIndex) => {
      // Before any page reads a cached translation: the cache key depends on the source text.
      translator.setSourceTags(sourceTags(index.content));
      setPack({ status: 'ready', index });
    };
    (async () => {
      // v3: content/graph.json. Without one, the static v2 pack (content/content.json).
      let raw: unknown = null;
      try {
        const res = await fetch(GRAPH_URL);
        if (res.ok) raw = await res.json();
      } catch {
        raw = null;
      }
      if (run.cancelled) return;
      if (isGraphJson(raw)) {
        const index = parseGraph(raw);
        graphRef.current = index;
        setGraph({ status: 'ready', index });
        setPack({ status: 'ready', index: EMPTY_PACK });
        return;
      }
      setGraph({ status: 'none' });
      if (!isPackJson(raw)) {
        const res = await fetch(CONTENT_URL);
        if (!res.ok) throw new Error(`Could not load ${CONTENT_URL} (HTTP ${res.status})`);
        raw = await res.json();
      }
      // eslint-disable-next-line @typescript-eslint/no-unnecessary-condition -- set by the cleanup
      if (!run.cancelled) activate(parseContent(raw));
    })().catch((error: unknown) => {
      if (run.cancelled) return;
      setGraph((g) => (g.status === 'loading' ? { status: 'error', error: asError(error) } : g));
      setPack({ status: 'error', error: asError(error) });
    });
    return () => {
      run.cancelled = true;
    };
  }, []);

  const openSession = useCallback((start: SessionStart): Promise<ContentIndex | null> => {
    const g = graphRef.current;
    if (g === null) return Promise.resolve(null);
    const k = packKey(start);
    let p = pending.current.get(k);
    if (!p) {
      p = (async () => {
        const selected = selectConcepts(g.graph, start.concept);
        if (selected.length === 0) return null;
        const files = await Promise.all(selected.map((c) => loadBankFile(c)));
        const bank = new Map(files.map((f) => [f.concept, f.questions]));
        const content = sessionContent(g.graph, bank, start.concept, {
          seed: start.seed,
          classLang: start.classLang,
        });
        return content ? parseContent(content) : null;
      })();
      pending.current.set(k, p);
      p.catch(() => pending.current.delete(k));
    }
    return p.then((index) => {
      if (index) {
        translator.setSourceTags(sourceTags(index.content));
        setPack({ status: 'ready', index });
        setKey(k);
      }
      return index;
    });
  }, []);

  const api = useMemo<ContentApi>(
    () => ({ graph, pack, key, openSession }),
    [graph, pack, key, openSession],
  );
  return (
    <ContentApiContext.Provider value={api}>
      <ContentContext.Provider value={pack}>{children}</ContentContext.Provider>
    </ContentApiContext.Provider>
  );
}

/** The content pack for the current page (session pack in v3). */
export function useContent(): ContentState {
  return useContext(ContentContext) ?? { status: 'loading' };
}

/** The v3 concept graph (status `none` on a static v2 pack). */
export function useGraph(): GraphState {
  return useContext(ContentApiContext).graph;
}

// eslint-disable-next-line react-refresh/only-export-components -- the hook belongs here
export function useContentApi(): ContentApi {
  return useContext(ContentApiContext);
}
