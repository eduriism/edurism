// Pure helpers shared by the result, repair, words and retry pages (F5).
import { cachedKeyTerm } from '../api/prefetch';
import { translator, type Translator } from '../api/translate';
import { localized, type ContentIndex } from '../content/load';
import type { Entry, KeyTerm, LocalizedText, Question } from '../content/types';
import type { Diagnosis } from '../engine/types';

/** Button styles (utilities defined in index.css). */
export const BTN_PRIMARY = 'btn-primary';
export const BTN_SECONDARY = 'btn-secondary';

export type NextRoute = '/repair' | '/words' | '/retry';

/** The screen after the result; null for 'unknown' (nothing was asked, so no next step). */
export function nextAfterResult(outcome: Diagnosis['outcome']): NextRoute | null {
  if (outcome === 'unknown') return null;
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
 * The answer the retry of the entry exercise is graded against: the entry's own `answer`
 * (required in v2 content). Undefined without one: the retry then says the exercise is missing
 * instead of grading against some other item.
 */
export function retryAnswer(entry: Entry): string | undefined {
  return entry.answer !== undefined && entry.answer !== '' ? entry.answer : undefined;
}

/**
 * The new practice question on `conceptId` for the repair fallback (contract 7c.1), in content
 * order: one not asked at all during the diagnosis; else one not asked in the class language;
 * else one answered wrong. Undefined when there is none (then the repair goes straight to the
 * retry; a question is never invented).
 */
export function freshQuestion(
  index: ContentIndex,
  conceptId: string,
  answers: readonly { ask: { questionId: string; lang: 'class' | 'think' }; correct: boolean }[],
): Question | undefined {
  const list = index.questionsByConcept.get(conceptId) ?? [];
  const asked = new Set(answers.map((a) => a.ask.questionId));
  const askedInClass = new Set(
    answers.filter((a) => a.ask.lang === 'class').map((a) => a.ask.questionId),
  );
  const wrong = new Set(answers.filter((a) => !a.correct).map((a) => a.ask.questionId));
  return (
    list.find((q) => !asked.has(q.id)) ??
    list.find((q) => !askedInClass.has(q.id)) ??
    list.find((q) => wrong.has(q.id))
  );
}

/**
 * Key terms for `ids`, in the given order; the first definition of each id wins (questions
 * first, then entries: entry key terms count as blocking words too).
 */
export function blockingTerms(index: ContentIndex, ids: readonly string[]): KeyTerm[] {
  const found = new Map<string, KeyTerm>();
  const wanted = new Set(ids);
  const lists = [
    ...index.content.questions.map((q) => q.key_terms),
    ...index.content.entries.map((e) => e.key_terms ?? []),
  ];
  for (const list of lists) {
    for (const kt of list) {
      if (wanted.has(kt.id) && !found.has(kt.id)) found.set(kt.id, kt);
    }
  }
  return ids.map((id) => found.get(id)).filter((kt): kt is KeyTerm => kt !== undefined);
}

/**
 * True when key term `termId` in `lang` is a shipped machine translation: some question or entry
 * that carries the term has `translation_status[lang] === "machine"`.
 */
export function keyTermIsMachine(index: ContentIndex, termId: string, lang: string): boolean {
  const items = [...index.content.questions, ...index.content.entries];
  return items.some(
    (item) =>
      (item.key_terms ?? []).some((kt) => kt.id === termId && kt.text[lang] !== undefined) &&
      item.translation_status?.[lang] === 'machine',
  );
}

export function languageName(code: string, uiLang: string): string {
  try {
    return new Intl.DisplayNames([uiLang], { type: 'language' }).of(code) ?? code;
  } catch {
    return code;
  }
}

/**
 * A key term in `lang` from a cached machine translation (POST /translate) of any question or
 * entry that uses it. Entry key terms (e.g. "width") only occur on entries.
 */
export function cachedTerm(
  index: ContentIndex,
  termId: string,
  lang: string,
  t: Translator = translator,
): { text: string; lang: string } | null {
  const fromQuestions = cachedKeyTerm(index.content, termId, lang, t);
  if (fromQuestions) return fromQuestions;
  for (const e of index.content.entries) {
    if (!(e.key_terms ?? []).some((kt) => kt.id === termId)) continue;
    const hit = t.cached(e.id, lang)?.keyTerms.find((kt) => kt.id === termId);
    if (hit && hit.text !== '') return { text: hit.text, lang };
  }
  return null;
}
