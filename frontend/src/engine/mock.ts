// Scripted mock engine (Plan B). Same signature as the real engine in BUILD_PLAN 1.3,
// so `index.ts` can swap between them with a one-line change. It works with any content:
//
// - It walks down the map from the entry concept, at most MAX_STEPS concepts that have a
//   question. The next concept is the first prerequisite with a question (or, failing that,
//   the first prerequisite with a question somewhere below it).
// - Each concept: its first question in the class language. If that is wrong and the question
//   has think-language text, the same question in the think language.
// - Right in the class language: stop. Wrong in class, right in think: stop with outcome
//   `language`. Otherwise go one concept further down.
// - Result: the deepest concept answered wrong (in every language asked) is the root; if no
//   answer was wrong, outcome `none`.
//
// It is fully deterministic: the seed is accepted but not used.
import type { Content } from '../content/types';
import type { Ask, AskLang, Diagnosis, Engine, EngineOptions } from './types';

type Outcome = Diagnosis['outcome'];

const FINAL_CONFIDENCE = 0.92;
const START_CONFIDENCE = 0.5;
const MAX_STEPS = 3;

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

/** Concepts to walk: entry concept, then down the prerequisites, only concepts with a question. */
function walk(content: Content, entryConcept: string, hasQuestion: (c: string) => boolean) {
  const byId = new Map(content.concepts.map((c) => [c.id, c]));
  const below = (c: string) => conceptClosure(content, c).some(hasQuestion);
  const chain: string[] = [];
  let current: string | undefined = entryConcept;
  while (current !== undefined && chain.length < MAX_STEPS) {
    if (hasQuestion(current)) chain.push(current);
    const prereqs: readonly string[] = byId.get(current)?.prereqs ?? [];
    current = prereqs.find(hasQuestion) ?? prereqs.find(below);
  }
  return chain;
}

export function createEngine(content: Content, opts: EngineOptions): Engine {
  const entry = content.entries.find((e) => e.id === opts.entryId);
  if (!entry) throw new Error(`Unknown entry: ${opts.entryId}`);

  const questionsById = new Map(content.questions.map((q) => [q.id, q]));
  const hasText =
    opts.hasText ??
    ((questionId: string, lang: string) => questionsById.get(questionId)?.text[lang] !== undefined);
  const langCode = (lang: AskLang) => (lang === 'class' ? opts.classLang : opts.thinkLang);
  const twoLangs = opts.thinkLang !== opts.classLang;

  // First question of each concept (content order) with class-language text.
  const firstQuestion = new Map<string, string>();
  for (const q of content.questions) {
    if (!firstQuestion.has(q.concept) && hasText(q.id, langCode('class'))) {
      firstQuestion.set(q.concept, q.id);
    }
  }
  const closure = conceptClosure(content, entry.concept);
  const chain = walk(content, entry.concept, (c) => firstQuestion.has(c));

  const log: { ask: Ask; correct: boolean }[] = [];

  const hypotheses: string[] = [];
  for (const root of [...closure, 'none']) {
    hypotheses.push(`${root}|0`);
    if (twoLangs) hypotheses.push(`${root}|1`);
  }

  /** Where the walk stands: the next ask, or the result once it stopped. */
  function state(): {
    next: Ask | null;
    root: string | null;
    languageBarrier: boolean;
    outcome: Outcome;
  } {
    let i = 0;
    let root: string | null = null;
    for (const concept of chain) {
      const questionId = firstQuestion.get(concept) ?? '';
      const classAnswer = log[i];
      if (!classAnswer)
        return {
          next: { questionId, lang: 'class' },
          root,
          languageBarrier: false,
          outcome: 'none',
        };
      i++;
      if (classAnswer.correct) break;
      if (twoLangs && hasText(questionId, langCode('think'))) {
        const thinkAnswer = log[i];
        if (!thinkAnswer)
          return {
            next: { questionId, lang: 'think' },
            root,
            languageBarrier: false,
            outcome: 'none',
          };
        i++;
        if (thinkAnswer.correct) {
          return { next: null, root: null, languageBarrier: true, outcome: 'language' };
        }
      }
      root = concept;
    }
    return {
      next: null,
      root,
      languageBarrier: false,
      outcome: root === null ? 'none' : 'concept',
    };
  }

  function confidence(): number {
    const total = Math.max(1, chain.length);
    return Math.min(
      FINAL_CONFIDENCE,
      state().next === null
        ? FINAL_CONFIDENCE
        : START_CONFIDENCE + ((FINAL_CONFIDENCE - START_CONFIDENCE) * log.length) / (total * 2),
    );
  }

  const engine: Engine = {
    next() {
      const n = state().next;
      return n ? { ...n } : null;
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
      const t = state();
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
      const t = state();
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
      // Entry key terms count as blocking words too (same as the real engine).
      if (t.languageBarrier) {
        for (const kt of entry.key_terms ?? []) if (!blocking.includes(kt.id)) blocking.push(kt.id);
      }

      if (log.length === 0) {
        // Nothing could be asked: claim nothing, like the real engine.
        return {
          outcome: 'unknown',
          root: null,
          languageBarrier: false,
          confidence: confidence(),
          pLanguageBarrier,
          mastered: [],
          blockingTermIds: [],
          questionsAsked: 0,
        };
      }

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
