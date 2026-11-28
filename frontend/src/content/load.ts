import { contentSchema } from './schema';
import type { Concept, Content, Entry, LocalizedText, Question, Repair } from './types';

export interface ContentIndex {
  content: Content;
  concepts: ReadonlyMap<string, Concept>;
  questions: ReadonlyMap<string, Question>;
  entries: ReadonlyMap<string, Entry>;
  repairs: ReadonlyMap<string, Repair>;
  /** Questions per concept id, in content order. */
  questionsByConcept: ReadonlyMap<string, readonly Question[]>;
}

export class ContentError extends Error {
  override name = 'ContentError';
}

export const CONTENT_URL = `${import.meta.env.BASE_URL}content/content.json`;

function indexById<T extends { id: string }>(items: readonly T[], kind: string): Map<string, T> {
  const map = new Map<string, T>();
  for (const item of items) {
    if (map.has(item.id)) throw new ContentError(`Duplicate ${kind} id "${item.id}"`);
    map.set(item.id, item);
  }
  return map;
}

function assertAcyclic(concepts: ReadonlyMap<string, Concept>): void {
  const state = new Map<string, 'visiting' | 'done'>();
  const visit = (id: string, path: string[]): void => {
    const s = state.get(id);
    if (s === 'done') return;
    if (s === 'visiting')
      throw new ContentError(`Prerequisite cycle: ${[...path, id].join(' → ')}`);
    state.set(id, 'visiting');
    for (const p of concepts.get(id)?.prereqs ?? []) visit(p, [...path, id]);
    state.set(id, 'done');
  };
  for (const id of concepts.keys()) visit(id, []);
}

/** Validates raw JSON against the contract plus referential checks, then indexes it. */
export function parseContent(raw: unknown): ContentIndex {
  const parsed = contentSchema.safeParse(raw);
  if (!parsed.success) {
    throw new ContentError(`content.json does not match the contract: ${parsed.error.message}`);
  }
  const content = parsed.data;

  const concepts = indexById(content.concepts, 'concept');
  const questions = indexById(content.questions, 'question');
  const entries = indexById(content.entries, 'entry');

  const needConcept = (cid: string, where: string): void => {
    if (!concepts.has(cid)) throw new ContentError(`${where} refers to unknown concept "${cid}"`);
  };
  for (const c of content.concepts) for (const p of c.prereqs) needConcept(p, `Concept "${c.id}"`);
  for (const q of content.questions) needConcept(q.concept, `Question "${q.id}"`);
  for (const e of content.entries) needConcept(e.concept, `Entry "${e.id}"`);
  for (const t of content.topics ?? []) {
    if (!entries.has(t.entry_id))
      throw new ContentError(`Topic refers to unknown entry "${t.entry_id}"`);
  }

  const repairs = new Map<string, Repair>();
  for (const r of content.repairs) {
    needConcept(r.concept, 'Repair');
    if (repairs.has(r.concept)) throw new ContentError(`Duplicate repair for "${r.concept}"`);
    for (const step of r.steps) {
      for (const ex of step.exercises) {
        if (!questions.has(ex)) {
          throw new ContentError(`Repair "${r.concept}" refers to unknown question "${ex}"`);
        }
      }
    }
    repairs.set(r.concept, r);
  }
  assertAcyclic(concepts);

  const questionsByConcept = new Map<string, Question[]>();
  for (const q of content.questions) {
    const list = questionsByConcept.get(q.concept) ?? [];
    list.push(q);
    questionsByConcept.set(q.concept, list);
  }

  return { content, concepts, questions, entries, repairs, questionsByConcept };
}

export async function loadContent(
  fetchImpl: typeof fetch = fetch,
  url: string = CONTENT_URL,
): Promise<ContentIndex> {
  const res = await fetchImpl(url);
  if (!res.ok) throw new ContentError(`Could not load ${url} (HTTP ${res.status})`);
  return parseContent(await res.json());
}

/** Picks the first language that has text, e.g. `localized(q.text, thinkLang, 'en')`. */
export function localized(
  text: LocalizedText,
  ...langs: string[]
): { text: string; lang: string } | null {
  for (const lang of langs) {
    const value = text[lang];
    if (value !== undefined && value !== '') return { text: value, lang };
  }
  return null;
}
