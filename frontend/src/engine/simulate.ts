// Simulated learner (BUILD_PLAN 1.3). Used by the parity traces (scripts/export-traces.ts)
// and the teacher view's sample class. Simulated learners test the search, not the teaching.
import type { Content } from '../content/types';
import {
  conceptClosure,
  createEngine,
  hypothesisId,
  makeMastery,
  NO_ROOT,
  pCorrect,
} from './engine';
import { LEARNER_SEED_OFFSET, mulberry32 } from './rng';
import type { Ask, Diagnosis, EngineOptions } from './types';

/** What is really going on with the simulated learner. */
export interface LearnerTruth {
  /** Root concept id, or "none" for no math gap. */
  root: string;
  langBarrier: boolean;
}

/** One diagnosis step: the ask, the simulated answer and the top hypothesis after the update. */
export interface SimStep {
  i: number;
  ask: Ask;
  correct: boolean;
  /** Top hypothesis id after this answer, e.g. "ccss_7_sp_c_5|0". */
  top: string;
  /** Its posterior probability. */
  topP: number;
}

export interface SimResult {
  truth: LearnerTruth;
  steps: SimStep[];
  diagnosis: Diagnosis;
  /** Final posterior, hypothesis id → probability, in engine order. */
  posterior: ReadonlyMap<string, number>;
  /** True if the diagnosis found the learner's true root and language barrier. */
  correct: boolean;
}

function topOf(posterior: ReadonlyMap<string, number>): [string, number] {
  let best: [string, number] = ['', -Infinity];
  for (const [id, p] of posterior) if (p > best[1]) best = [id, p];
  return best;
}

/**
 * Runs a full diagnosis against a simulated learner.
 *
 * - The engine is `createEngine(content, opts)`, so `opts.seed` drives the engine RNG.
 * - The learner RNG is `mulberry32(opts.seed + 1000003)`, one call per answer:
 *   `correct = rng() < P(correct | truth)`, using the same likelihood table as the engine
 *   (slip 0.10, guess 0.08, P_LANG 0.30). Concepts outside the entry's map count as mastered.
 * - Deterministic: the same content, options and truth always give the same result.
 *
 * @example simulateLearner(content, { entryId: 'entry_linear_eq', thinkLang: 'en', classLang: 'de', seed: 2026 }, { root: 'ccss_7_ee_b_4_a', langBarrier: false })
 */
export function simulateLearner(
  content: Content,
  opts: EngineOptions,
  truth: LearnerTruth,
): SimResult {
  const engine = createEngine(content, opts);
  const learnerRng = mulberry32(opts.seed + LEARNER_SEED_OFFSET);
  const entry = content.entries.find((e) => e.id === opts.entryId);
  const isMastered = makeMastery(content, entry ? conceptClosure(content, entry.concept) : []);
  const conceptOf = new Map(content.questions.map((q) => [q.id, q.concept]));

  const steps: SimStep[] = [];
  for (let ask = engine.next(); ask !== null; ask = engine.next()) {
    const concept = conceptOf.get(ask.questionId) ?? '';
    const p = pCorrect(isMastered(concept, truth.root), truth.langBarrier, ask.lang);
    const correct = learnerRng() < p;
    engine.answer(ask, correct);
    const [top, topP] = topOf(engine.posterior());
    steps.push({ i: steps.length, ask, correct, top, topP });
  }

  const diagnosis = engine.result();
  const found = hypothesisId(diagnosis.root ?? NO_ROOT, diagnosis.languageBarrier);
  return {
    truth: { ...truth },
    steps,
    diagnosis,
    posterior: engine.posterior(),
    correct: found === hypothesisId(truth.root, truth.langBarrier),
  };
}

/**
 * Simulates `count` learners, learner k with seed `baseSeed + k`. `truthFor(k)` picks each
 * learner's truth (keep it deterministic, e.g. from a fixed list). For the teacher view.
 */
export function simulateClass(
  content: Content,
  opts: Omit<EngineOptions, 'seed'>,
  count: number,
  baseSeed: number,
  truthFor: (k: number) => LearnerTruth,
): SimResult[] {
  const out: SimResult[] = [];
  for (let k = 0; k < count; k++)
    out.push(simulateLearner(content, { ...opts, seed: baseSeed + k }, truthFor(k)));
  return out;
}
