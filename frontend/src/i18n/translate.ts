import en from './locales/en.json';
import de from './locales/de.json';
import tr from './locales/tr.json';
import es from './locales/es.json';

export type MessageKey = keyof typeof en;
type Messages = Partial<Record<MessageKey, string>>;

export const UI_LANGS = ['en', 'de', 'tr', 'es'] as const;
export type UiLang = (typeof UI_LANGS)[number];

const catalogs: Record<UiLang, Messages> = { en, de, tr, es };

/** UI language for any BCP-47 tag: a prepared one if available, otherwise English. */
export function resolveUiLang(lang: string): UiLang {
  const base = lang.toLowerCase().split('-')[0] ?? '';
  return (UI_LANGS as readonly string[]).includes(base) ? (base as UiLang) : 'en';
}

/** Looks up `key` in `lang`, falling back to English. `{name}` placeholders are filled from params. */
export function translate(
  lang: UiLang,
  key: MessageKey,
  params?: Record<string, string | number>,
): string {
  const template = catalogs[lang][key] ?? en[key];
  if (params === undefined) return template;
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in params ? String(params[name]) : match,
  );
}
