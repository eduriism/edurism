// Simulated class for the teacher view (F7). Sample data only: every learner here is
// generated in the browser from a fixed seed. Nothing is fetched or stored.
import { subgraphIds } from '../components/conceptMapLayout';
import type { Content } from '../content/types';
import { NO_ROOT } from '../engine/engine';
import { mulberry32 } from '../engine/rng';
import { simulateLearner, type LearnerTruth } from '../engine/simulate';
import type { Diagnosis } from '../engine/types';
import { languageBarrierLikely } from '../pages/flow';

export const CLASS_SIZE = 24;
export const CLASS_SEED = 2026;
/** Share of learners (who think in another language) with a language barrier. */
const P_BARRIER = 0.3;
/** Share of learners who share the class's common gap; the rest are spread evenly. */
const P_COMMON_GAP = 0.5;

export interface SimulatedLearner {
  /** 0-based position in the class. */
  index: number;
  entryId: string;
  thinkLang: string;
  classLang: string;
  /** Engine seed for this learner. */
  seed: number;
  /** The simulated learner's real situation (root "none" = no math gap). */
  truth: LearnerTruth;
  diagnosis: Diagnosis;
  /** True if the diagnosis found the true root and language barrier. */
  matchedTruth: boolean;
}

export interface ConceptCount {
  conceptId: string;
  count: number;
  /** count / class size, 0..1 */
  share: number;
}

export interface ClassSummary {
  seed: number;
  size: number;
  learners: SimulatedLearner[];
  /** Concepts shown on the map: union of every used entry's subgraph, in content order. */
  mapConceptIds: string[];
  /** Diagnosed root counts for every map concept (0 included), in content order. */
  rootCounts: ConceptCount[];
  /** Concepts with at least one learner, most learners first (ties: content order). */
  reteachOrder: ConceptCount[];
  /** Learners per teacher-view group; always sums to `size`. */
  groups: Record<LearnerGroup, number>;
  /** Learners for whom a language barrier is likely (any group). */
  languageBarrierCount: number;
  /** languageBarrierCount / size, 0..1 */
  languageBarrierShare: number;
  /** Learners whose diagnosis matched their simulated truth (engine quality, not shown to teachers). */
  matchedTruthCount: number;
}

/**
 * How the teacher view groups a learner. `unclear`: the engine's top guess is weaker
 * than all other explanations together (confidence < CLEAR_CONFIDENCE), so we don't
 * count it as a starting point.
 */
export type LearnerGroup = Exclude<Diagnosis['outcome'], 'unknown'> | 'unclear';
export const CLEAR_CONFIDENCE = 0.5;

export function groupOf(d: Diagnosis): LearnerGroup {
  // 'unknown' (nothing could be asked) is never a starting point either.
  return d.outcome === 'unknown' || d.confidence < CLEAR_CONFIDENCE ? 'unclear' : d.outcome;
}

export interface SimulateClassOptions {
  seed?: number;
  size?: number;
}

function pick<T>(rng: () => number, items: readonly T[]): T {
  const item = items[Math.floor(rng() * items.length)];
  if (item === undefined) throw new Error('pick() from an empty list');
  return item;
}

/** Languages a learner on this entry could think in: the class language plus prepared ones. */
function thinkLangPool(content: Content, entryId: string, classLang: string): string[] {
  const entry = content.entries.find((e) => e.id === entryId);
  if (!entry) return [classLang];
  const inMap = new Set(subgraphIds(content.concepts, entry.concept));
  const langs = new Set<string>([classLang, ...Object.keys(entry.text)]);
  for (const q of content.questions) {
    if (inMap.has(q.concept)) for (const l of Object.keys(q.text)) langs.add(l);
  }
  return [...langs].sort();
}

/** Root candidates the engine can detect: map concepts with at least one question. */
function rootCandidates(content: Content, entryConcept: string): string[] {
  const asked = new Set(content.questions.map((q) => q.concept));
  return subgraphIds(content.concepts, entryConcept).filter((id) => asked.has(id));
}

/**
 * Simulates a class: each learner gets a true hypothesis (root concept × language
 * barrier), answers the engine's questions as a seeded simulated learner, and ends
 * with the engine's diagnosis. Same seed → same class.
 */
export function simulateClass(content: Content, options: SimulateClassOptions = {}): ClassSummary {
  const seed = options.seed ?? CLASS_SEED;
  const size = options.size ?? CLASS_SIZE;
  const rng = mulberry32(seed);

  const entries = content.entries;
  if (entries.length === 0) throw new Error('Content has no entries');

  // One common gap per entry, so the class has a visible pattern.
  const commonGap = new Map<string, string>();
  for (const entry of entries) {
    const candidates = rootCandidates(content, entry.concept);
    commonGap.set(entry.id, candidates.length > 0 ? pick(rng, candidates) : NO_ROOT);
  }

  const learners: SimulatedLearner[] = [];
  for (let i = 0; i < size; i++) {
    const entry = entries[i % entries.length];
    if (!entry) continue;
    const classLang = entry.class_language;
    const thinkLang = pick(rng, thinkLangPool(content, entry.id, classLang));
    const candidates = rootCandidates(content, entry.concept);

    const root =
      rng() < P_COMMON_GAP
        ? (commonGap.get(entry.id) ?? NO_ROOT)
        : pick(rng, [...candidates, NO_ROOT]);
    const langBarrier = thinkLang !== classLang && rng() < P_BARRIER;
    const truth: LearnerTruth = { root, langBarrier };

    const learnerSeed = seed + 1 + i;
    const sim = simulateLearner(
      content,
      { entryId: entry.id, thinkLang, classLang, seed: learnerSeed },
      truth,
    );
    learners.push({
      index: i,
      entryId: entry.id,
      thinkLang,
      classLang,
      seed: learnerSeed,
      truth,
      diagnosis: sim.diagnosis,
      matchedTruth: sim.correct,
    });
  }

  return summarize(content, seed, learners);
}

/** Pure aggregation of diagnoses (exported for tests). */
export function summarize(
  content: Content,
  seed: number,
  learners: SimulatedLearner[],
): ClassSummary {
  const size = learners.length;
  const share = (n: number) => (size === 0 ? 0 : n / size);

  const usedEntries = new Set(learners.map((l) => l.entryId));
  const inMap = new Set<string>();
  for (const entry of content.entries) {
    if (usedEntries.has(entry.id)) {
      for (const id of subgraphIds(content.concepts, entry.concept)) inMap.add(id);
    }
  }

  const counts = new Map<string, number>();
  const groups: Record<LearnerGroup, number> = { concept: 0, language: 0, none: 0, unclear: 0 };
  let languageBarrierCount = 0;
  for (const l of learners) {
    const d = l.diagnosis;
    const group = groupOf(d);
    groups[group] += 1;
    if (languageBarrierLikely(d)) languageBarrierCount += 1;
    if (group === 'concept' && d.root !== null) {
      counts.set(d.root, (counts.get(d.root) ?? 0) + 1);
      inMap.add(d.root);
    }
  }

  const mapConceptIds = content.concepts.map((c) => c.id).filter((id) => inMap.has(id));
  const rootCounts = mapConceptIds.map((conceptId) => {
    const count = counts.get(conceptId) ?? 0;
    return { conceptId, count, share: share(count) };
  });
  const reteachOrder = rootCounts
    .map((c, order) => ({ c, order }))
    .filter(({ c }) => c.count > 0)
    .sort((a, b) => b.c.count - a.c.count || a.order - b.order)
    .map(({ c }) => c);

  return {
    seed,
    size,
    learners,
    mapConceptIds,
    rootCounts,
    reteachOrder,
    groups,
    languageBarrierCount,
    languageBarrierShare: share(languageBarrierCount),
    matchedTruthCount: learners.filter((l) => l.matchedTruth).length,
  };
}
