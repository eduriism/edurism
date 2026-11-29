// Display helpers for graph texts (concept names, area titles, examples).
import { localized } from './load';
import type { LocalizedText, TranslationStatus } from './types';
import type { ShownText } from './machine';

/** First of `langs` (then English) that has text; `auto` = machine translation. */
export function graphText(
  text: LocalizedText,
  status: Partial<Record<string, TranslationStatus>>,
  langs: readonly (string | null | undefined)[],
): ShownText | null {
  const wanted = langs.filter((l): l is string => typeof l === 'string' && l !== '');
  const hit = localized(text, ...wanted, 'en');
  return hit ? { ...hit, auto: status[hit.lang] === 'machine' } : null;
}
