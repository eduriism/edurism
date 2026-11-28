// Pure helpers shared by the result, repair, words and retry pages (F5).
import { localized, type ContentIndex } from '../content/load';
import type { Entry, KeyTerm, LocalizedText, Question } from '../content/types';
import type { Diagnosis } from '../engine/types';

export const BTN_PRIMARY =
  'inline-flex min-h-11 items-center justify-center rounded-lg bg-primary px-6 py-2 text-base font-semibold text-surface-raised hover:bg-primary-strong';
export const BTN_SECONDARY =
  'inline-flex min-h-11 items-center justify-center rounded-lg border-2 border-primary px-4 py-2 text-base font-semibold text-primary hover:bg-primary/10';

export type NextRoute = '/repair' | '/words' | '/retry';

export function nextAfterResult(outcome: Diagnosis['outcome']): NextRoute {
  if (outcome === 'concept') return '/repair';
  if (outcome === 'language') return '/words';
  return '/retry';
}

/** "If a language barrier is also likely" (BUILD_PLAN 1.3, result mapping). */
export function languageBarrierLikely(d: Diagnosis): boolean {
  return d.languageBarrier || d.pLanguageBarrier >= 0.5;
}

/** Language the repair steps are shown in: the think language when the language may be in the way. */
export function repairLanguage(d: Diagnosis, thinkLang: string, classLang: string): string {
  return languageBarrierLikely(d) ? thinkLang : classLang;
}

/** First available text, trying `langs` in order, then English, then anything. */
export function pickText(
  text: LocalizedText,
  ...langs: (string | null | undefined)[]
): { text: string; lang: string } | null {
  const wanted = langs.filter((l): l is string => typeof l === 'string' && l !== '');
  const hit = localized(text, ...wanted, 'en');
  if (hit) return hit;
  for (const [lang, value] of Object.entries(text)) {
    if (value !== undefined && value !== '') return { text: value, lang };
  }
  return null;
}

export function conceptName(
  index: ContentIndex,
  id: string,
  ...langs: (string | null | undefined)[]
): { text: string; lang: string } {
  const concept = index.concepts.get(id);
  return (concept ? pickText(concept.name, ...langs) : null) ?? { text: id, lang: 'en' };
}

/**
 * The question used to grade the retry of the entry exercise. The contract has
 * no answer on entries, so (like the entry exercise screen) we use the first
 * question of the entry concept, which is the same task.
 */
export function retryQuestion(index: ContentIndex, entry: Entry): Question | undefined {
  return index.questionsByConcept.get(entry.concept)?.[0];
}

/** Key terms for `ids`, in the given order; the first definition of each id wins. */
export function blockingTerms(index: ContentIndex, ids: readonly string[]): KeyTerm[] {
  const found = new Map<string, KeyTerm>();
  const wanted = new Set(ids);
  for (const q of index.content.questions) {
    for (const kt of q.key_terms) {
      if (wanted.has(kt.id) && !found.has(kt.id)) found.set(kt.id, kt);
    }
  }
  return ids.map((id) => found.get(id)).filter((kt): kt is KeyTerm => kt !== undefined);
}

export function languageName(code: string, uiLang: string): string {
  try {
    return new Intl.DisplayNames([uiLang], { type: 'language' }).of(code) ?? code;
  } catch {
    return code;
  }
}
