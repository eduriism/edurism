// Data contract v3: the concept graph (content/graph.json) and the question bank
// (content/bank/<concept id>.json). Source of truth: docs/DECISIONS.md → "Data contract v3".
// A diagnosis never runs on the whole graph: content/session.ts builds a small v2-shaped pack.
import { z } from 'zod';
import type { AnswerType, KeyTerm, LocalizedText, TranslationStatus } from './types';

export type Level = 'school' | 'high_school' | 'university';
type StatusMap = Partial<Record<string, TranslationStatus>>;

export interface SourceRecord {
  id: string;
  name: string;
  url?: string;
  license: string;
  attribution: string;
  note?: string;
}

export interface GraphConcept {
  id: string;
  level: Level;
  area: string;
  layer: number;
  prereqs: string[];
  name: LocalizedText;
  statement: LocalizedText;
  translation_status: StatusMap;
  source_id: string;
  /** Number of bank questions (the concept is offered with at least `min_questions`). */
  questions: number;
  code?: string;
  review?: string;
}

export interface Area {
  id: string;
  level: Level;
  title: LocalizedText;
  translation_status: StatusMap;
}

export interface LevelInfo {
  id: Level;
  title: LocalizedText;
  translation_status: StatusMap;
}

export interface Example {
  id: string;
  level: Level;
  text: LocalizedText;
  translation_status: StatusMap;
}

export interface Graph {
  version: string;
  /** Languages every text is prepared in (the class language is one of them). */
  languages: string[];
  min_questions: number;
  sources: SourceRecord[];
  levels: LevelInfo[];
  areas: Area[];
  concepts: GraphConcept[];
  examples: Example[];
}

export interface BankQuestion {
  id: string;
  concept: string;
  answer: string;
  answer_type: AnswerType;
  text: LocalizedText;
  key_terms: KeyTerm[];
  translation_status: StatusMap;
  source_id: string;
  source_ref?: { name: string; url?: string };
  origin?: string;
  review?: string;
}

export interface BankFile {
  concept: string;
  questions: BankQuestion[];
}

const id = z.string().min(1);
const localizedText = z.record(z.string(), z.string());
const status = z.record(z.string(), z.enum(['human', 'reviewed', 'machine']));
const level = z.enum(['school', 'high_school', 'university']);
const keyTerm = z.object({ id, text: localizedText });

export const graphSchema: z.ZodType<Graph> = z.object({
  version: z.string().regex(/^3\./),
  languages: z.array(z.string()),
  min_questions: z.number().int().min(1),
  sources: z.array(
    z.object({
      id,
      name: z.string(),
      url: z.string().optional(),
      license: z.string(),
      attribution: z.string(),
      note: z.string().optional(),
    }),
  ),
  levels: z.array(z.object({ id: level, title: localizedText, translation_status: status })),
  areas: z.array(z.object({ id, level, title: localizedText, translation_status: status })),
  concepts: z.array(
    z.object({
      id,
      level,
      area: id,
      layer: z.number().int().min(0),
      prereqs: z.array(id),
      name: localizedText,
      statement: localizedText,
      translation_status: status,
      source_id: id,
      questions: z.number().int().min(0),
      code: z.string().optional(),
      review: z.string().optional(),
    }),
  ),
  examples: z.array(z.object({ id, level, text: localizedText, translation_status: status })),
});

export const bankSchema: z.ZodType<BankFile> = z.object({
  concept: id,
  questions: z.array(
    z.object({
      id,
      concept: id,
      answer: z.string().min(1),
      answer_type: z.enum(['integer', 'decimal', 'fraction']),
      text: localizedText,
      key_terms: z.array(keyTerm).default([]),
      translation_status: status,
      source_id: id,
      source_ref: z.object({ name: z.string(), url: z.string().optional() }).optional(),
      origin: z.string().optional(),
      review: z.string().optional(),
    }),
  ),
});

/** True for a v3 graph file (as opposed to a v2 content pack). */
export function isGraphJson(raw: unknown): boolean {
  if (typeof raw !== 'object' || raw === null) return false;
  const r = raw as Record<string, unknown>;
  return typeof r.version === 'string' && r.version.startsWith('3.') && Array.isArray(r.areas);
}

export interface GraphIndex {
  graph: Graph;
  concepts: ReadonlyMap<string, GraphConcept>;
  areas: ReadonlyMap<string, Area>;
  sources: ReadonlyMap<string, SourceRecord>;
}

export class GraphError extends Error {
  override name = 'GraphError';
}

export function parseGraph(raw: unknown): GraphIndex {
  const parsed = graphSchema.safeParse(raw);
  if (!parsed.success)
    throw new GraphError(`graph.json does not match the contract: ${parsed.error.message}`);
  const graph = parsed.data;
  return {
    graph,
    concepts: new Map(graph.concepts.map((c) => [c.id, c])),
    areas: new Map(graph.areas.map((a) => [a.id, a])),
    sources: new Map(graph.sources.map((s) => [s.id, s])),
  };
}

export const covered = (g: GraphIndex, conceptId: string): boolean =>
  (g.concepts.get(conceptId)?.questions ?? 0) >= g.graph.min_questions;

// `import.meta.env` is Vite's; the Node scripts (scripts/export-sessions.ts) have none.
const BASE = (import.meta.env as ImportMetaEnv | undefined)?.BASE_URL ?? '/';
export const GRAPH_URL = `${BASE}content/graph.json`;

export const bankUrl = (conceptId: string): string =>
  `${BASE}content/bank/${encodeURIComponent(conceptId)}.json`;

/** Bank files are immutable for a build: one fetch per concept per page load. */
const bankCache = new Map<string, Promise<BankFile>>();

export function loadBankFile(
  conceptId: string,
  fetchImpl: typeof fetch = fetch,
): Promise<BankFile> {
  let p = bankCache.get(conceptId);
  if (!p) {
    const once = () =>
      fetchImpl(bankUrl(conceptId)).then((res) => {
        if (!res.ok) throw new GraphError(`Could not load the questions of ${conceptId}`);
        return res.json() as Promise<unknown>;
      });
    // One retry: a dev server re-syncing content/ (or a flaky network) can fail a single fetch.
    p = once()
      .catch(once)
      .then((raw) => {
        const parsed = bankSchema.safeParse(raw);
        if (!parsed.success) throw new GraphError(`Bad bank file for ${conceptId}`);
        return parsed.data;
      });
    p.catch(() => bankCache.delete(conceptId));
    bankCache.set(conceptId, p);
  }
  return p;
}

/** Test hook. */
export function clearBankCache(): void {
  bankCache.clear();
}
