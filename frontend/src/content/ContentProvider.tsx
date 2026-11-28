import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { loadContent, type ContentIndex } from './load';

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
        if (!cancelled) setState({ status: 'ready', index });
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
