// Scripted mock engine (Plan B). Same signature as the real engine in BUILD_PLAN 1.3,
// so `index.ts` can swap between them with a one-line change.
//
// - `entry_derivative` (Leo): walks down the map deriv_quotient -> alg_frac -> frac_add,
//   all in the class language, and ends with outcome `concept`, root `frac_add`.
// - `entry_rectangle`: asks the word problem in the class language, then in the think
//   language, and ends with outcome `language`. If there is no separate think language
//   it asks the plain area question instead and ends with outcome `none`.
// - Any other entry: walks the first-prerequisite chain (max 3 concepts) in the class
//   language; the deepest wrongly answered concept is the root.
//
// It is fully deterministic: the seed is accepted but not used.
import type { Content } from '../content/types';
import type { Ask, AskLang, Diagnosis, Engine, EngineOptions } from './types';

type Outcome = Diagnosis['outcome'];
interface Step {
  concept: string;
  lang: AskLang;
}
interface Script {
  steps: Step[];
  /** Fixed result, or `null` to derive the root from the answers. */
  fixed: { outcome: Outcome; root: string | null; languageBarrier: boolean } | null;
}

const FINAL_CONFIDENCE = 0.92;
const START_CONFIDENCE = 0.5;
const MAX_GENERIC_STEPS = 3;

function sameAsk(a: Ask, b: Ask): boolean {
  return a.questionId === b.questionId && a.lang === b.lang;
}

/** Entry concept plus all its transitive prerequisites, in content order. */
function conceptClosure(content: Content, entryConcept: string): string[] {
  const byId = new Map(content.concepts.map((c) => [c.id, c]));
  const seen = new Set<string>();
  const stack = [entryConcept];
  while (stack.length > 0) {
    const id = stack.pop() as string;
    if (seen.has(id)) continue;
    seen.add(id);
    for (const p of byId.get(id)?.prereqs ?? []) stack.push(p);
  }
  const ordered = content.concepts.map((c) => c.id).filter((id) => seen.has(id));
  // Keep ids that are referenced but missing from `concepts` too.
  for (const id of seen) if (!ordered.includes(id)) ordered.push(id);
  return ordered;
}

/** True if `ancestor` is a transitive prerequisite of `concept`. */
function dependsOn(content: Content, concept: string, ancestor: string): boolean {
  return concept !== ancestor && conceptClosure(content, concept).includes(ancestor);
}

function buildScript(
  content: Content,
  entryId: string,
  entryConcept: string,
  thinkAvailable: boolean,
): Script {
  if (entryId === 'entry_derivative') {
    return {
      steps: [
        { concept: 'deriv_quotient', lang: 'class' },
        { concept: 'alg_frac', lang: 'class' },
        { concept: 'frac_add', lang: 'class' },
      ],
      fixed: { outcome: 'concept', root: 'frac_add', languageBarrier: false },
    };
  }
  if (entryId === 'entry_rectangle') {
    return thinkAvailable
      ? {
          steps: [
            { concept: 'area_rect_word', lang: 'class' },
            { concept: 'area_rect_word', lang: 'think' },
          ],
          fixed: { outcome: 'language', root: null, languageBarrier: true },
        }
      : {
          steps: [
            { concept: 'area_rect_word', lang: 'class' },
            { concept: 'area_rect', lang: 'class' },
          ],
          fixed: { outcome: 'none', root: null, languageBarrier: false },
        };
  }
  const byId = new Map(content.concepts.map((c) => [c.id, c]));
  const steps: Step[] = [];
  let current: string | undefined = entryConcept;
  while (current !== undefined && steps.length < MAX_GENERIC_STEPS) {
    steps.push({ concept: current, lang: 'class' });
    current = byId.get(current)?.prereqs[0];
  }
  return { steps, fixed: null };
}

export function createEngine(content: Content, opts: EngineOptions): Engine {
  const entry = content.entries.find((e) => e.id === opts.entryId);
  if (!entry) throw new Error(`Unknown entry: ${opts.entryId}`);

  const questionsById = new Map(content.questions.map((q) => [q.id, q]));
  const hasText =
    opts.hasText ??
    ((questionId: string, lang: string) => questionsById.get(questionId)?.text[lang] !== undefined);
  const langCode = (lang: AskLang) => (lang === 'class' ? opts.classLang : opts.thinkLang);

  const thinkAvailable =
    opts.thinkLang !== opts.classLang &&
    content.questions.some((q) => q.concept === entry.concept && hasText(q.id, opts.thinkLang));

  const closure = conceptClosure(content, entry.concept);
  const script = buildScript(content, entry.id, entry.concept, thinkAvailable);

  // Resolve the script to concrete asks: first question of that concept (content order)
  // not used yet in that language and with text available. Steps without a question are skipped.
  const asks: Ask[] = [];
  for (const step of script.steps) {
    const q = content.questions.find(
      (cand) =>
        cand.concept === step.concept &&
        hasText(cand.id, langCode(step.lang)) &&
        !asks.some((a) => sameAsk(a, { questionId: cand.id, lang: step.lang })),
    );
    if (q) asks.push({ questionId: q.id, lang: step.lang });
  }

  const log: { ask: Ask; correct: boolean }[] = [];

  const hypotheses: string[] = [];
  for (const root of [...closure, 'none']) {
    hypotheses.push(`${root}|0`);
    if (opts.thinkLang !== opts.classLang) hypotheses.push(`${root}|1`);
  }

  function top(): { root: string | null; languageBarrier: boolean; outcome: Outcome } {
    if (script.fixed) return script.fixed;
    // Generic: deepest (last asked) wrongly answered concept is the root.
    let root: string | null = null;
    for (const h of log)
      if (!h.correct) root = questionsById.get(h.ask.questionId)?.concept ?? root;
    return { root, languageBarrier: false, outcome: root === null ? 'none' : 'concept' };
  }

  function confidence(): number {
    if (asks.length === 0) return FINAL_CONFIDENCE;
    return START_CONFIDENCE + ((FINAL_CONFIDENCE - START_CONFIDENCE) * log.length) / asks.length;
  }

  const engine: Engine = {
    next() {
      return asks[log.length] ?? null;
    },
    answer(ask, correct) {
      const expected = engine.next();
      if (expected === null) throw new Error('Engine has stopped');
      if (!sameAsk(expected, ask)) {
        throw new Error(
          `Unexpected ask ${ask.questionId}/${ask.lang}, expected ${expected.questionId}/${expected.lang}`,
        );
      }
      log.push({ ask: { ...ask }, correct });
    },
    posterior() {
      const t = top();
      const topId = `${t.root ?? 'none'}|${t.languageBarrier ? 1 : 0}`;
      const c = confidence();
      const rest = hypotheses.length > 1 ? (1 - c) / (hypotheses.length - 1) : 0;
      const map = new Map<string, number>();
      for (const h of hypotheses) map.set(h, h === topId ? c : rest);
      if (!map.has(topId)) map.set(topId, c);
      return map;
    },
    history() {
      return log.map((h) => ({ ask: { ...h.ask }, correct: h.correct }));
    },
    done() {
      return engine.next() === null;
    },
    result() {
      const t = top();
      let pLanguageBarrier = 0;
      for (const [h, p] of engine.posterior()) if (h.endsWith('|1')) pLanguageBarrier += p;

      const mastered = closure.filter(
        (c) => t.root === null || (c !== t.root && !dependsOn(content, c, t.root)),
      );

      // Key terms of questions answered wrong in the class language and right in the think language.
      const blocking: string[] = [];
      const add = (questionId: string) => {
        for (const kt of questionsById.get(questionId)?.key_terms ?? []) {
          if (!blocking.includes(kt.id)) blocking.push(kt.id);
        }
      };
      const wrongInClass = new Set(
        log.filter((h) => h.ask.lang === 'class' && !h.correct).map((h) => h.ask.questionId),
      );
      for (const h of log) {
        if (h.ask.lang === 'think' && h.correct && wrongInClass.has(h.ask.questionId))
          add(h.ask.questionId);
      }
      // The scripted language outcome always shows words, even if the learner's answers didn't fit.
      if (t.languageBarrier && blocking.length === 0) for (const h of log) add(h.ask.questionId);

      return {
        outcome: t.outcome,
        root: t.root,
        languageBarrier: t.languageBarrier,
        confidence: confidence(),
        pLanguageBarrier,
        mastered,
        blockingTermIds: blocking,
        questionsAsked: log.length,
      };
    },
  };
  return engine;
}
