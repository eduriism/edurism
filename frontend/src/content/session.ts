// Session content: the small content pack one diagnosis runs on (data contract v3).
// Line-by-line port of backend/engine/session.py (read its docstring for the rules); both must
// build the same JSON for the same graph, bank, start, seed and class language (parity test in
// backend/tests/test_parity.py, via scripts/export-traces.ts).
import type { BankQuestion, Graph, GraphConcept } from './graph';
import type { Concept, Content, Entry, Question, Source } from './types';

export const ENTRY_PREFIX = 'entry__';
export const MAX_CONCEPTS = 12;
export const PER_CONCEPT = 6;
/** Prior weight of a suspect root (intake), relative to 1 for every other root. */
export const SUSPECT_WEIGHT = 3;

export type Bank = ReadonlyMap<string, readonly BankQuestion[]>;

export const entryIdFor = (questionId: string): string => ENTRY_PREFIX + questionId;

function sourceOf(graph: Graph, sourceId: string | undefined): Source | undefined {
  const s = graph.sources.find((x) => x.id === sourceId);
  if (!s) return undefined;
  const out: Source = { name: s.name, license: s.license };
  if (s.url) out.url = s.url;
  return out;
}

/** Rules 1-3: selected concept ids in selection order (start first); [] if not covered. */
export function selectConcepts(
  graph: Graph,
  start: string,
  maxConcepts: number = MAX_CONCEPTS,
): string[] {
  const concepts = new Map<string, GraphConcept>(graph.concepts.map((c) => [c.id, c]));
  const minQ = graph.min_questions;
  // The graph's question counts decide, so only the selected concepts' banks are fetched.
  const covered = (cid: string) => (concepts.get(cid)?.questions ?? 0) >= minQ;
  if (!concepts.has(start) || !covered(start)) return [];

  const distance = new Map<string, number>([[start, 0]]);
  const order: string[] = [start];
  const queue: string[] = [start];
  for (let head = 0; head < queue.length; head++) {
    const cid = queue[head] as string;
    for (const p of (concepts.get(cid) as GraphConcept).prereqs) {
      if (concepts.has(p) && !distance.has(p)) {
        distance.set(p, (distance.get(cid) as number) + 1);
        order.push(p);
        queue.push(p);
      }
    }
  }
  const discovery = new Map(order.map((c, i) => [c, i]));

  const closureCache = new Map<string, Set<string>>();
  const closure = (cid: string): Set<string> => {
    let seen = closureCache.get(cid);
    if (!seen) {
      seen = new Set<string>();
      const stack = [...(concepts.get(cid) as GraphConcept).prereqs];
      while (stack.length > 0) {
        const x = stack.pop() as string;
        if (seen.has(x) || !concepts.has(x)) continue;
        seen.add(x);
        stack.push(...(concepts.get(x) as GraphConcept).prereqs);
      }
      closureCache.set(cid, seen);
    }
    return seen;
  };

  const selected = [start];
  let maxD = 0;
  for (const d of distance.values()) if (d > maxD) maxD = d;
  for (let d = 1; d <= maxD; d++) {
    const level = order.filter((c) => distance.get(c) === d && covered(c));
    if (level.length === 0) continue;
    const room = maxConcepts - selected.length;
    if (room <= 0) break;
    if (level.length <= room) {
      selected.push(...level);
      continue;
    }
    const score = new Map(level.map((c) => [c, selected.filter((s) => closure(s).has(c)).length]));
    const ranked = [...level].sort(
      (a, b) =>
        (score.get(b) as number) - (score.get(a) as number) ||
        (discovery.get(a) as number) - (discovery.get(b) as number),
    );
    selected.push(...ranked.slice(0, room));
    break;
  }
  return selected;
}

/** Rule 4: nearest selected ancestors, walking through unselected concepts. */
export function sessionPrereqs(graph: Graph, selected: readonly string[]): Map<string, string[]> {
  const concepts = new Map<string, GraphConcept>(graph.concepts.map((c) => [c.id, c]));
  const chosen = new Set(selected);
  const out = new Map<string, string[]>();
  for (const cid of selected) {
    const found: string[] = [];
    const seen = new Set<string>();
    const stack = [...(concepts.get(cid) as GraphConcept).prereqs].reverse();
    while (stack.length > 0) {
      const x = stack.pop() as string;
      if (seen.has(x) || !concepts.has(x)) continue;
      seen.add(x);
      if (chosen.has(x)) {
        if (!found.includes(x)) found.push(x);
        continue;
      }
      stack.push(...[...(concepts.get(x) as GraphConcept).prereqs].reverse());
    }
    out.set(cid, found);
  }
  return out;
}

function layers(
  selected: readonly string[],
  prereqs: ReadonlyMap<string, readonly string[]>,
): Map<string, number> {
  const layer = new Map<string, number>();
  const depth = (cid: string): number => {
    let d = layer.get(cid);
    if (d === undefined) {
      const ps = prereqs.get(cid) ?? [];
      d = ps.length === 0 ? 0 : 1 + Math.max(...ps.map(depth));
      layer.set(cid, d);
    }
    return d;
  };
  for (const cid of selected) depth(cid);
  return layer;
}

function question(graph: Graph, q: BankQuestion): Question {
  const rec: Question = {
    id: q.id,
    concept: q.concept,
    answer: q.answer,
    answer_type: q.answer_type,
    text: { ...q.text },
    key_terms: q.key_terms.map((t) => ({ ...t })),
    mistakes: [],
    translation_status: { ...q.translation_status },
  };
  const src = sourceOf(graph, q.source_id);
  if (src) rec.source = src;
  return rec;
}

export interface SessionOptions {
  seed: number;
  classLang: string;
  maxConcepts?: number;
  perConcept?: number;
}

/** The session pack (v2 content shape), or null if the start concept isn't covered. */
export function sessionContent(
  graph: Graph,
  bank: Bank,
  start: string,
  opts: SessionOptions,
): Content | null {
  const selected = selectConcepts(graph, start, opts.maxConcepts ?? MAX_CONCEPTS);
  if (selected.length === 0) return null;
  if (selected.some((c) => !bank.has(c))) throw new Error('sessionContent: bank not loaded');
  const perConcept = opts.perConcept ?? PER_CONCEPT;
  const concepts = new Map<string, GraphConcept>(graph.concepts.map((c) => [c.id, c]));
  const prereqs = sessionPrereqs(graph, selected);
  const layer = layers(selected, prereqs);
  const index = new Map(selected.map((c, i) => [c, i]));
  const ordered = [...selected].sort(
    (a, b) =>
      (layer.get(a) as number) - (layer.get(b) as number) ||
      (index.get(a) as number) - (index.get(b) as number),
  );

  const startQuestions = bank.get(start) as readonly BankQuestion[];
  const entryQ = startQuestions[opts.seed % startQuestions.length] as BankQuestion;

  const outConcepts: Concept[] = ordered.map((cid) => {
    const c = concepts.get(cid) as GraphConcept;
    const rec: Concept = {
      id: cid,
      layer: layer.get(cid) as number,
      prereqs: prereqs.get(cid) as string[],
      name: { ...c.name },
      statement: { ...c.statement },
      translation_status: { ...c.translation_status },
    };
    const src = sourceOf(graph, c.source_id);
    if (src) rec.source = src;
    return rec;
  });

  const outQuestions: Question[] = [];
  for (const cid of ordered) {
    let n = 0;
    for (const q of bank.get(cid) ?? []) {
      if (q.id === entryQ.id) continue;
      if (n >= perConcept) break;
      outQuestions.push(question(graph, q));
      n++;
    }
  }

  const entry: Entry = {
    id: entryIdFor(entryQ.id),
    persona: 'learner',
    concept: start,
    class_language: opts.classLang,
    text: { ...entryQ.text },
    answer: entryQ.answer,
    answer_type: entryQ.answer_type,
    key_terms: entryQ.key_terms.map((t) => ({ ...t })),
    translation_status: { ...entryQ.translation_status },
  };
  const src = sourceOf(graph, entryQ.source_id);
  if (src) entry.source = src;
  return {
    version: graph.version,
    concepts: outConcepts,
    questions: outQuestions,
    entries: [entry],
    repairs: [],
  };
}

/** Engine prior weights for intake's suspects that made it into the session (or undefined). */
export function priorFor(
  suspects: readonly string[],
  session: Content,
): Record<string, number> | undefined {
  const ids = new Set(session.concepts.map((c) => c.id));
  const kept = suspects.filter((s) => ids.has(s));
  if (kept.length === 0) return undefined;
  return Object.fromEntries(kept.map((s) => [s, SUSPECT_WEIGHT]));
}
