// "Auto-translated" labels for shipped content (contract 7c.2) and the official statement text.
import { localized } from './load';
import type { Concept, Content, LocalizedText, TranslationStatus } from './types';

type StatusMap = Partial<Record<string, TranslationStatus>> | undefined;

/** v2 content and later: every non-English text was translated by the pipeline (machine). */
export function isV2(content: Content): boolean {
  return Number.parseInt(content.version, 10) >= 2;
}

/**
 * True when the text in `lang` is a machine translation. Uses `status` when the item has one;
 * without a status, non-English text of v2 content counts as machine (English is the source).
 */
export function isMachineText(content: Content, status: StatusMap, lang: string): boolean {
  if (status) return status[lang] === 'machine';
  return isV2(content) && lang !== 'en';
}

export interface ShownText {
  text: string;
  lang: string;
  /** Machine translation: show "auto-translated". */
  auto: boolean;
}

/** First of `langs` (then English) that has text, with its machine flag. */
export function shown(
  content: Content,
  text: LocalizedText,
  status: StatusMap,
  langs: readonly (string | null | undefined)[],
): ShownText | null {
  const wanted = langs.filter((l): l is string => typeof l === 'string' && l !== '');
  const hit = localized(text, ...wanted, 'en');
  return hit ? { ...hit, auto: isMachineText(content, status, hit.lang) } : null;
}

/**
 * The official standard text of a concept, per language: `statement` (v2: en verbatim plus
 * translations), else the English `source.statement`. Empty when the concept has none.
 */
export function statementText(concept: Concept): LocalizedText {
  if (concept.statement && Object.keys(concept.statement).length > 0) return concept.statement;
  return concept.source?.statement ? { en: concept.source.statement } : {};
}

/**
 * Display tweaks for statement text (not a change of wording): markdown `*italics*` markers are
 * dropped, and words inside inline math keep their spaces in KaTeX (`P(A and B)`).
 */
export function displayStatement(text: string): string {
  return text
    .replace(/\*/g, '')
    .replace(
      /\$([^$]+)\$/g,
      (_m, math: string) => `$${math.replace(/ ([A-Za-z]{2,}) /g, '\\text{ $1 }')}$`,
    );
}

/**
 * Marks a text picked by `textFor` (api/prefetch.ts) as "auto-translated" when the shipped text
 * in that language is a machine translation too, not only a POST /translate result (7c.2).
 */
export function withStatus<T extends { lang: string; auto: boolean }>(
  hit: T | null,
  status: StatusMap,
): T | null {
  if (hit === null || hit.auto) return hit;
  return status?.[hit.lang] === 'machine' ? { ...hit, auto: true } : hit;
}

/**
 * Languages every question and entry is shipped in (v2: en, de, tr, es). The class language is
 * limited to these: the diagnosis asks in the class language, and only shipped text can be
 * asked there (no AI call during a diagnosis).
 */
export function preparedLanguages(content: Content): string[] {
  const items = [...content.questions, ...content.entries];
  const first = items[0];
  if (!first) return [];
  return Object.keys(first.text).filter((lang) =>
    items.every((item) => (item.text[lang] ?? '') !== ''),
  );
}
