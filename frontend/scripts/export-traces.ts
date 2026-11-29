// Exports TypeScript engine traces for the TS ↔ Python parity test (BUILD_PLAN 1.3, F6).
//
// Usage (from frontend/):
//   npx tsx scripts/export-traces.ts <parity_cases.json> <outdir> [content.json]
// content.json defaults to the cases file's "content" field (relative to the repo root), then
// ../content/content.json, then public/content/content.json, then
// src/content/fixture/content.json (first one that exists).
//
// INPUT: parity_cases.json is either an array of cases or { "cases": [...] }. One case:
//   { "id"?: "leo_2026",            // optional; used for the file name
//     "seed": 2026, "entry_id": "entry_linear_eq", "think_lang": "en", "class_lang": "de",
//     "learner": { "root": "ccss_7_ee_b_4_a", "lang_barrier": false } }   // root "none" = no math gap
//
// OUTPUT: one file per case, <outdir>/<id>.json, or <outdir>/case_<NN>.json (NN = zero-padded
// index in the cases file) when the case has no id. Trace format (BUILD_PLAN 1.3):
//   { "seed": 2026, "entry_id": "entry_linear_eq", "think_lang": "en", "class_lang": "de",
//     "learner": { "root": "ccss_7_ee_b_4_a", "lang_barrier": false },
//     "steps": [ { "i": 0, "question_id": "ccss_7_ee_b_4_a_1", "lang": "think", "correct": false,
//                  "top": "ccss_7_ee_b_4_a|0", "top_p": 0.143 } ],          // top after this answer
//     "result": { "outcome": "concept", "root": "ccss_7_ee_b_4_a", "language_barrier": false,
//                 "confidence": 0.93, "p_language_barrier": 0.12, "questions_asked": 7,
//                 "mastered": ["int_mul", ...], "blocking_term_ids": [] },
//     "posterior": { "int_mul|0": 0.001, ... } }      // final posterior, engine order
// Probabilities are written as full-precision JS doubles (JSON.stringify), never rounded.
// Parity: question ids, langs, correctness and result must be identical; every probability
// (top_p, confidence, p_language_barrier, posterior) within 1e-9.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { contentSchema } from '../src/content/schema';
import type { Content } from '../src/content/types';
import { simulateLearner } from '../src/engine/simulate';

interface ParityCase {
  id?: string;
  seed: number;
  entry_id: string;
  think_lang: string;
  class_lang: string;
  learner: { root: string; lang_barrier: boolean };
  /** Engine prior weights per root (v3 sessions: intake's suspects). */
  prior?: Record<string, number>;
}

function fail(message: string): never {
  console.error(`export-traces: ${message}`);
  process.exit(1);
}

function readJson(path: string): unknown {
  try {
    return JSON.parse(readFileSync(path, 'utf8')) as unknown;
  } catch (e) {
    return fail(`cannot read ${path}: ${String(e)}`);
  }
}

function isCase(x: unknown): x is ParityCase {
  if (typeof x !== 'object' || x === null) return false;
  const c = x as Record<string, unknown>;
  const l = c.learner as Record<string, unknown> | undefined;
  return (
    typeof c.seed === 'number' &&
    Number.isInteger(c.seed) &&
    typeof c.entry_id === 'string' &&
    typeof c.think_lang === 'string' &&
    typeof c.class_lang === 'string' &&
    (c.id === undefined || typeof c.id === 'string') &&
    typeof l === 'object' &&
    typeof l.root === 'string' &&
    typeof l.lang_barrier === 'boolean'
  );
}

export function traceFor(content: Content, c: ParityCase) {
  const sim = simulateLearner(
    content,
    {
      entryId: c.entry_id,
      thinkLang: c.think_lang,
      classLang: c.class_lang,
      seed: c.seed,
      ...(c.prior ? { prior: c.prior } : {}),
    },
    { root: c.learner.root, langBarrier: c.learner.lang_barrier },
  );
  const d = sim.diagnosis;
  return {
    seed: c.seed,
    entry_id: c.entry_id,
    think_lang: c.think_lang,
    class_lang: c.class_lang,
    learner: { root: c.learner.root, lang_barrier: c.learner.lang_barrier },
    steps: sim.steps.map((s) => ({
      i: s.i,
      question_id: s.ask.questionId,
      lang: s.ask.lang,
      correct: s.correct,
      top: s.top,
      top_p: s.topP,
    })),
    result: {
      outcome: d.outcome,
      root: d.root,
      language_barrier: d.languageBarrier,
      confidence: d.confidence,
      p_language_barrier: d.pLanguageBarrier,
      questions_asked: d.questionsAsked,
      mastered: d.mastered,
      blocking_term_ids: d.blockingTermIds,
    },
    posterior: Object.fromEntries(sim.posterior),
  };
}

function main(argv: string[]): void {
  const [casesPath, outdir, contentArg] = argv;
  if (casesPath === undefined || outdir === undefined) {
    fail('usage: npx tsx scripts/export-traces.ts <parity_cases.json> <outdir> [content.json]');
  }
  const here = dirname(fileURLToPath(import.meta.url));
  const raw = readJson(casesPath);
  // A cases file of the form { "content": "<path relative to the repo root>", "cases": [...] }
  // names its own content (same rule as backend/engine/trace.py).
  const docContent = Array.isArray(raw)
    ? undefined
    : (raw as { content?: unknown } | null)?.content;
  const contentPath =
    contentArg ??
    (typeof docContent === 'string'
      ? resolve(here, '../..', docContent)
      : [
          resolve(here, '../../content/content.json'),
          resolve(here, '../public/content/content.json'),
          resolve(here, '../src/content/fixture/content.json'),
        ].find((p) => existsSync(p)));
  if (contentPath === undefined) fail('no content.json found; pass one as the third argument');

  const parsed = contentSchema.safeParse(readJson(contentPath));
  if (!parsed.success) fail(`invalid content ${contentPath}: ${parsed.error.message}`);
  const content = parsed.data;

  const list: unknown = Array.isArray(raw) ? raw : (raw as { cases?: unknown } | null)?.cases;
  if (!Array.isArray(list)) fail('parity cases must be an array or { "cases": [...] }');

  mkdirSync(outdir, { recursive: true });
  const width = String(list.length).length;
  list.forEach((c: unknown, i: number) => {
    if (!isCase(c)) fail(`case ${i} is malformed: ${JSON.stringify(c)}`);
    const name = c.id ?? `case_${String(i).padStart(Math.max(2, width), '0')}`;
    if (!/^[\w.-]+$/.test(name)) fail(`case ${i} has an unsafe id: ${name}`);
    writeFileSync(
      join(outdir, `${name}.json`),
      `${JSON.stringify(traceFor(content, c), null, 2)}\n`,
    );
  });
  console.log(`export-traces: wrote ${list.length} traces to ${outdir} (content: ${contentPath})`);
}

main(process.argv.slice(2));
