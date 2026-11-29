// Real diagnosis engine: docs/BUILD_PLAN.md section 1.3, docs/DECISIONS.md E1–E6.
//
// backend/engine/engine.py did not exist when this was written, so this file follows the
// spec in section 1.3. The Python port must match it line by line. Ambiguities resolved here
// (the Python engine must do the same):
//
//  1. Concept set C = entry concept + transitive prerequisites, ordered by position in
//     `content.concepts` (content order). Ids referenced as prereqs but missing from
//     `concepts` are appended in discovery order (should not happen with valid content).
//  2. Hypothesis order: for each root in [...C, "none"]: "<root>|0", then "<root>|1" (the
//     "|1" only when thinkLang !== classLang). Every sum over hypotheses (normalisation,
//     P(correct), entropy, pLanguageBarrier) runs in this order, left to right, starting at 0.
//  3. Prior: uniform, 1 / |H| for each hypothesis. With `opts.prior` (root -> weight, 1 for
//     unlisted roots; both barrier bits share their root's weight): w / Σw, Σ left to right.
//  4. Actions: questions in content order whose concept is in C. "class" requires
//     hasText(q, classLang); "think" requires thinkLang !== classLang and hasText(q, thinkLang).
//     Default hasText = question.text[lang] is a non-empty string. Repair exercises
//     (questions listed in repairs[].steps[].exercises) are excluded so they stay fresh for
//     the repair path (BUILD_PLAN 1.3 "Actions"; same as backend/engine/engine.py).
//  5. Bayes update: post_h = prior_h * L_h(o), then divide each by the sum (order of rule 2).
//     If the sum is 0 (impossible with these likelihoods) the posterior is left unchanged.
//  6. Entropy in bits: -Σ p·log2(p), skipping p <= 0. Expected information gain of an action:
//     H(post) - (pC·H(post|correct) + pW·H(post|wrong)), pC = Σ p_h·L_h, pW = 1 - pC;
//     an outcome term with probability <= 0 is skipped.
//  7. Ties: every action with gain >= best - 1e-12, in action order (rule 4, "class" before
//     "think"), then ties[floor(rng() * ties.length)].
//  8. RNG consumption: the engine picks its next action lazily and caches it. rng() is called
//     exactly once per pick, i.e. once per diagnosis step, no matter how often next() is called
//     (React may call it many times). answer() makes the pick first if next() was not called,
//     so replaying stored answers without calling next() consumes the RNG identically.
//     No rng() call when the engine has stopped (rule 9).
//  9. Stop check (done()), in this order: questions asked >= 12; top posterior >= 0.90;
//     no action left. Checked before picking, so a stopped engine never calls rng().
// 10. answer() accepts any action that is available and not yet asked (normally the one from
//     next()); otherwise it throws. Answering after the engine stopped throws.
// 11. Top hypothesis = first hypothesis (rule 2 order) with the strictly largest posterior.
// 12. Result: root = top root (null for "none"); languageBarrier = the top hypothesis's lang
//     bit; outcome = "concept" if root !== null, else "language" if languageBarrier, else
//     "none". confidence = top posterior. pLanguageBarrier = Σ posterior of "|1" hypotheses.
//     mastered = concepts of C (content order) mastered under the top root.
//     Exception: no question asked (no action at all, e.g. no class-language text): outcome
//     "unknown", root null, languageBarrier false, mastered and blockingTermIds empty;
//     confidence and pLanguageBarrier still report the (prior) posterior. Same in Python.
// 13. Blocking words (same as `_blocking_terms` in backend/engine/engine.py): empty unless the
//     top hypothesis has a language barrier. Otherwise: for each question in content order that
//     was answered wrong in the class language and right in the think language, its key_terms
//     ids in order; then the entry's key_terms ids. Deduplicated, first position kept.
import type { Content, Question } from '../content/types';
import { mulberry32 } from './rng';
import type { Ask, AskLang, Diagnosis, Engine, EngineOptions } from './types';

export const SLIP = 0.1;
export const GUESS = 0.08;
export const P_LANG = 0.3;
export const STOP_CONFIDENCE = 0.9;
export const MAX_QUESTIONS = 12;
export const TIE_EPSILON = 1e-12;
export const NO_ROOT = 'none';

export interface Hypothesis {
  id: string; // "<root>|0" or "<root>|1"
  root: string; // concept id or "none"
  langBarrier: boolean;
}

export const hypothesisId = (root: string, langBarrier: boolean): string =>
  `${root}|${langBarrier ? '1' : '0'}`;

/** Entry concept plus all its transitive prerequisites, in content order (rule 1). */
export function conceptClosure(content: Content, conceptId: string): string[] {
  const prereqs = new Map(content.concepts.map((c) => [c.id, c.prereqs]));
  const seen = new Set<string>();
  const discovered: string[] = [];
  const stack = [conceptId];
  while (stack.length > 0) {
    const id = stack.pop() as string;
    if (seen.has(id)) continue;
    seen.add(id);
    discovered.push(id);
    for (const p of prereqs.get(id) ?? []) stack.push(p);
  }
  const ordered = content.concepts.map((c) => c.id).filter((id) => seen.has(id));
  for (const id of discovered) if (!ordered.includes(id)) ordered.push(id);
  return ordered;
}

/**
 * Mastery table: `notMastered(root)` is the set of concepts that are not mastered when `root`
 * is the root gap: root itself and every concept that has root as a transitive prerequisite.
 */
export function makeMastery(content: Content, concepts: readonly string[]) {
  const closures = new Map(concepts.map((c) => [c, new Set(conceptClosure(content, c))]));
  return (concept: string, root: string): boolean => {
    if (root === NO_ROOT) return true;
    if (concept === root) return false;
    return !(closures.get(concept) ?? new Set(conceptClosure(content, concept))).has(root);
  };
}

/** P(correct | hypothesis) for a question of `concept` asked in `lang` (section 1.3 table). */
export function pCorrect(mastered: boolean, langBarrier: boolean, lang: AskLang): number {
  if (!mastered) return GUESS;
  if (langBarrier && lang === 'class') return P_LANG;
  return 1 - SLIP;
}

function entropy(p: readonly number[]): number {
  let h = 0;
  for (const x of p) if (x > 0) h -= x * Math.log2(x);
  return h;
}

function normalise(p: readonly number[]): number[] | null {
  let sum = 0;
  for (const x of p) sum += x;
  if (!(sum > 0)) return null;
  return p.map((x) => x / sum);
}

/** The real engine (BUILD_PLAN 1.3). Deterministic for a given content, options and seed. */
export function createEngine(content: Content, opts: EngineOptions): Engine {
  const entry = content.entries.find((e) => e.id === opts.entryId);
  if (!entry) throw new Error(`Unknown entry: ${opts.entryId}`);

  const twoLangs = opts.thinkLang !== opts.classLang;
  const questionsById = new Map<string, Question>(content.questions.map((q) => [q.id, q]));
  const hasText =
    opts.hasText ??
    ((questionId: string, lang: string) => {
      const t = questionsById.get(questionId)?.text[lang];
      return typeof t === 'string' && t.length > 0;
    });

  const concepts = conceptClosure(content, entry.concept);
  const inC = new Set(concepts);
  const isMastered = makeMastery(content, concepts);

  const hypotheses = listHypotheses(content, opts);

  interface Action {
    ask: Ask;
    key: string;
    /** P(correct | h) per hypothesis, in hypothesis order. */
    lik: number[];
    /** 1 - lik, precomputed (same doubles as the Python engine). */
    mis: number[];
  }
  const repairExercises = new Set(
    content.repairs.flatMap((r) => r.steps.flatMap((s) => s.exercises)),
  );
  const actions: Action[] = [];
  for (const q of content.questions) {
    if (!inC.has(q.concept) || repairExercises.has(q.id)) continue;
    const langs: AskLang[] = ['class', 'think'];
    for (const lang of langs) {
      if (lang === 'think' && !twoLangs) continue;
      if (!hasText(q.id, lang === 'class' ? opts.classLang : opts.thinkLang)) continue;
      const lik = hypotheses.map((h) =>
        pCorrect(isMastered(q.concept, h.root), h.langBarrier, lang),
      );
      actions.push({
        ask: { questionId: q.id, lang },
        key: `${q.id}/${lang}`,
        lik,
        mis: lik.map((x) => 1 - x),
      });
    }
  }
  const actionsByKey = new Map(actions.map((a) => [a.key, a]));

  const rng = mulberry32(opts.seed);
  let post: number[];
  if (opts.prior === undefined) {
    post = hypotheses.map(() => 1 / hypotheses.length);
  } else {
    // Prior weights per root (intake's suspects), 1 for unlisted roots; same loop as Python.
    const prior = opts.prior;
    const weights = hypotheses.map((h) => prior[h.root] ?? 1);
    let total = 0;
    for (const w of weights) total += w;
    post = weights.map((w) => w / total);
  }
  const log: { ask: Ask; correct: boolean }[] = [];
  const asked = new Set<string>();
  let pending: Action | null = null;

  function topIndex(): number {
    let best = 0;
    for (let i = 1; i < post.length; i++)
      if ((post[i] as number) > (post[best] as number)) best = i;
    return best;
  }

  function stopped(): boolean {
    if (log.length >= MAX_QUESTIONS) return true;
    if ((post[topIndex()] as number) >= STOP_CONFIDENCE) return true;
    return actions.every((a) => asked.has(a.key));
  }

  function update(p: readonly number[], lik: readonly number[], correct: boolean): number[] | null {
    return normalise(p.map((x, i) => x * (correct ? (lik[i] as number) : 1 - (lik[i] as number))));
  }

  // Same arithmetic, in the same order, as `_eig` in backend/engine/engine.py (parity).
  function gain(a: Action, h0: number): number {
    let pC = 0;
    let pW = 0;
    for (let i = 0; i < post.length; i++) {
      pC += (post[i] as number) * (a.lik[i] as number);
      pW += (post[i] as number) * (a.mis[i] as number);
    }
    let hC = 0;
    if (pC > 0) {
      for (let i = 0; i < post.length; i++) {
        const q = ((post[i] as number) * (a.lik[i] as number)) / pC;
        if (q > 0) hC -= q * Math.log2(q);
      }
    }
    let hW = 0;
    if (pW > 0) {
      for (let i = 0; i < post.length; i++) {
        const q = ((post[i] as number) * (a.mis[i] as number)) / pW;
        if (q > 0) hW -= q * Math.log2(q);
      }
    }
    return h0 - (pC * hC + pW * hW);
  }

  function pick(): Action | null {
    if (pending) return pending;
    if (stopped()) return null;
    const open = actions.filter((a) => !asked.has(a.key));
    const h0 = entropy(post);
    const gains = open.map((a) => gain(a, h0));
    let best = gains[0] as number;
    for (const g of gains) if (g > best) best = g;
    const ties = open.filter((_, i) => (gains[i] as number) >= best - TIE_EPSILON);
    pending = ties[Math.floor(rng() * ties.length)] ?? null;
    return pending;
  }

  const engine: Engine = {
    next() {
      const a = pick();
      return a ? { ...a.ask } : null;
    },
    answer(ask, correct) {
      if (pick() === null) throw new Error('Engine has stopped');
      const key = `${ask.questionId}/${ask.lang}`;
      const action = actionsByKey.get(key);
      if (!action) throw new Error(`Unknown ask ${key}`);
      if (asked.has(key)) throw new Error(`Already asked ${key}`);
      pending = null;
      asked.add(key);
      log.push({ ask: { ...action.ask }, correct });
      post = update(post, action.lik, correct) ?? post;
    },
    posterior() {
      return new Map(hypotheses.map((h, i) => [h.id, post[i] as number]));
    },
    history() {
      return log.map((h) => ({ ask: { ...h.ask }, correct: h.correct }));
    },
    done() {
      return pick() === null;
    },
    result(): Diagnosis {
      const ti = topIndex();
      const top = hypotheses[ti] as Hypothesis;
      const root = top.root === NO_ROOT ? null : top.root;
      let pLanguageBarrier = 0;
      for (let i = 0; i < hypotheses.length; i++)
        if ((hypotheses[i] as Hypothesis).langBarrier) pLanguageBarrier += post[i] as number;

      if (log.length === 0) {
        // Nothing was asked: the prior proves nothing, so no diagnosis is claimed.
        return {
          outcome: 'unknown',
          root: null,
          languageBarrier: false,
          confidence: post[ti] as number,
          pLanguageBarrier,
          mastered: [],
          blockingTermIds: [],
          questionsAsked: 0,
        };
      }

      const answered = (questionId: string, lang: AskLang, correct: boolean) =>
        log.some(
          (h) => h.ask.questionId === questionId && h.ask.lang === lang && h.correct === correct,
        );
      const blocking: string[] = [];
      if (top.langBarrier) {
        for (const q of content.questions) {
          if (!answered(q.id, 'class', false) || !answered(q.id, 'think', true)) continue;
          for (const kt of q.key_terms) if (!blocking.includes(kt.id)) blocking.push(kt.id);
        }
        for (const kt of entry.key_terms ?? []) if (!blocking.includes(kt.id)) blocking.push(kt.id);
      }

      return {
        outcome: root !== null ? 'concept' : top.langBarrier ? 'language' : 'none',
        root,
        languageBarrier: top.langBarrier,
        confidence: post[ti] as number,
        pLanguageBarrier,
        mastered: concepts.filter((c) => isMastered(c, top.root)),
        blockingTermIds: blocking,
        questionsAsked: log.length,
      };
    },
  };
  return engine;
}

/** Hypotheses for the engine's options, in engine order (rule 2). Handy for the teacher view. */
export function listHypotheses(
  content: Content,
  opts: Pick<EngineOptions, 'entryId' | 'thinkLang' | 'classLang'>,
): Hypothesis[] {
  const entry = content.entries.find((e) => e.id === opts.entryId);
  if (!entry) throw new Error(`Unknown entry: ${opts.entryId}`);
  const out: Hypothesis[] = [];
  for (const root of [...conceptClosure(content, entry.concept), NO_ROOT]) {
    out.push({ id: hypothesisId(root, false), root, langBarrier: false });
    if (opts.thinkLang !== opts.classLang)
      out.push({ id: hypothesisId(root, true), root, langBarrier: true });
  }
  return out;
}
