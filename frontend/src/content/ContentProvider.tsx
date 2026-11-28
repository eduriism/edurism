import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { loadContent, type ContentIndex } from './load';
import { sourceTags } from '../api/prefetch';
import { translator } from '../api/translate';

export type ContentState =
  | { status: 'loading' }
  | { status: 'ready'; index: ContentIndex }
  | { status: 'error'; error: Error };

const ContentContext = createContext<ContentState>({ status: 'loading' });

export function ContentProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<ContentState>({ status: 'loading' });

  useEffect(() => {
    let cancelled = false;
    loadContent().then(
      (index) => {
        if (cancelled) return;
        // Before any page reads a cached translation: the cache key depends on the source text.
        translator.setSourceTags(sourceTags(index.content));
        setState({ status: 'ready', index });
      },
      (error: unknown) => {
        if (!cancelled) {
          setState({
            status: 'error',
            error: error instanceof Error ? error : new Error(String(error)),
          });
        }
      },
    );
    return () => {
      cancelled = true;
    };
  }, []);

  return <ContentContext.Provider value={state}>{children}</ContentContext.Provider>;
}

export function useContent(): ContentState {
  return useContext(ContentContext);
}
