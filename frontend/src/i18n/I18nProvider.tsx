import { createContext, useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { textDirection } from '../lib/dir';
import { resolveUiLang, translate, type MessageKey, type UiLang } from './translate';

export interface I18nValue {
  lang: UiLang;
  dir: 'ltr' | 'rtl';
  /** Accepts any BCP-47 tag; unprepared languages fall back to English UI text. */
  setLang: (lang: string) => void;
  t: (key: MessageKey, params?: Record<string, string | number>) => string;
}

export const I18nContext = createContext<I18nValue | null>(null);

function initialLang(): UiLang {
  return resolveUiLang(typeof navigator === 'undefined' ? 'en' : navigator.language);
}

export function I18nProvider({ children, lang: forced }: { children: ReactNode; lang?: string }) {
  const [lang, setLangState] = useState<UiLang>(() =>
    forced !== undefined ? resolveUiLang(forced) : initialLang(),
  );
  const dir = textDirection(lang);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = dir;
  }, [lang, dir]);

  const setLang = useCallback((next: string) => {
    setLangState(resolveUiLang(next));
  }, []);

  const value = useMemo<I18nValue>(
    () => ({ lang, dir, setLang, t: (key, params) => translate(lang, key, params) }),
    [lang, dir, setLang],
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}
