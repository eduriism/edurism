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
 * The answer the retry of the entry exercise is graded against: the entry's own `answer` when it
 * has one (v2 content always does). Older content had none; there the first question of the
 * entry concept stood in for it (the same task).
 */
export function retryAnswer(index: ContentIndex, entry: Entry): string | undefined {
  if (entry.answer !== undefined && entry.answer !== '') return entry.answer;
  return index.questionsByConcept.get(entry.concept)?.[0]?.answer;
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
