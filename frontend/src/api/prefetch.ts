// Which texts to fetch from POST /translate after onboarding, and how to show them.
import type { Content, LocalizedText, TranslationStatus } from '../content/types';
import { translator, type Translator } from './translate';

/** Entry concept plus all transitive prerequisites (the concepts the diagnosis can ask about). */
function closure(content: Content, conceptId: string): Set<string> {
  const byId = new Map(content.concepts.map((c) => [c.id, c]));
  const seen = new Set<string>();
  const stack = [conceptId];
  while (stack.length > 0) {
    const id = stack.pop();
    if (id === undefined || seen.has(id)) continue;
    seen.add(id);
    stack.push(...(byId.get(id)?.prereqs ?? []));
  }
  return seen;
}

const hasLang = (text: LocalizedText, lang: string) => (text[lang] ?? '') !== '';

/** FNV-1a (32 bit) as 8 hex digits. Not cryptographic: it only has to notice a changed text. */
function shortHash(input: string): string {
  let h = 0x811c9dc5;
  for (let i = 0; i < input.length; i++) {
    h ^= input.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return (h >>> 0).toString(16).padStart(8, '0');
}

/**
 * Cache tag per question/entry id: a short hash of what POST /translate translates from (the
 * English text and key terms, plus the answer), the same inputs as the backend's source hash.
 * When the content changes, the tag changes and the old cached translation is ignored.
 */
export function sourceTags(content: Content): Map<string, string> {
  const tags = new Map<string, string>();
  for (const q of content.questions) {
    const terms = q.key_terms.map((kt) => [kt.id, kt.text.en ?? '']);
    tags.set(q.id, shortHash(JSON.stringify([q.text.en ?? '', terms, q.answer])));
  }
  for (const e of content.entries) {
    tags.set(e.id, shortHash(JSON.stringify([e.text.en ?? '', [], ''])));
  }
  return tags;
}

/**
 * Ids (entry id first, then question ids in content order) whose text is missing in `thinkLang`.
 * Empty when there is no think language, it equals the class language, or it is fully prepared.
 */
export function idsToTranslate(
  content: Content,
  entryId: string | null,
  thinkLang: string | null,
  classLang: string,
): string[] {
  if (entryId === null || thinkLang === null || thinkLang === classLang) return [];
  const entry = content.entries.find((e) => e.id === entryId);
  if (!entry) return [];
  const concepts = closure(content, entry.concept);
  const ids: string[] = [];
  if (!hasLang(entry.text, thinkLang)) ids.push(entry.id);
  for (const q of content.questions) {
    if (concepts.has(q.concept) && !hasLang(q.text, thinkLang)) ids.push(q.id);
  }
  return ids;
}

/** A key term in `lang` from a cached machine translation of any question that uses it. */
export function cachedKeyTerm(
  content: Content,
  termId: string,
  lang: string,
  t: Translator = translator,
): { text: string; lang: string } | null {
  for (const q of content.questions) {
    if (!q.key_terms.some((kt) => kt.id === termId)) continue;
    const hit = t.cached(q.id, lang)?.keyTerms.find((kt) => kt.id === termId);
    if (hit && hit.text !== '') return { text: hit.text, lang };
  }
  return null;
}

/**
 * Text for `id` in the first of `langs` that has it: prepared content first, then a cached
 * translation. `auto` is true for a machine translation (label it "auto-translated"): shipped
 * text whose `status[lang]` is "machine", or a result of POST /translate.
 */
export function textFor(
  text: LocalizedText,
  id: string,
  langs: readonly string[],
  status?: Partial<Record<string, TranslationStatus>>,
  t: Translator = translator,
): { text: string; lang: string; auto: boolean } | null {
  for (const lang of langs) {
    const value = text[lang];
    if (value !== undefined && value !== '') {
      return { text: value, lang, auto: status?.[lang] === 'machine' };
    }
    const hit = t.cached(id, lang);
    if (hit) return { text: hit.text, lang, auto: hit.status === 'machine' };
  }
  return null;
}
