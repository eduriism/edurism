// Exports TypeScript session packs and their engine traces for the v3 parity test
// (backend/tests/test_session_parity.py).
//
// Usage (from frontend/):
//   npx tsx scripts/export-sessions.ts <cases.json> <outdir> <content dir>
// cases.json: [{ "id", "start", "seed", "think_lang", "class_lang", "suspects": [...],
//               "learner": { "root", "lang_barrier" } }]
// <content dir> holds graph.json and bank/<concept>.json (the repo's content/ folder).
// OUTPUT per case: <id>.session.json (the pack from src/content/session.ts) and <id>.json (the
// engine trace on it, same format as scripts/export-traces.ts).
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { bankSchema, graphSchema, type BankQuestion } from '../src/content/graph';
import { priorFor, selectConcepts, sessionContent } from '../src/content/session';
import { simulateLearner } from '../src/engine/simulate';

interface SessionCase {
  id: string;
  start: string;
  seed: number;
  think_lang: string;
  class_lang: string;
  suspects: string[];
  learner: { root: string; lang_barrier: boolean };
}

function fail(message: string): never {
  console.error(`export-sessions: ${message}`);
  process.exit(1);
}

const readJson = (path: string): unknown => JSON.parse(readFileSync(path, 'utf8')) as unknown;

function main(argv: string[]): void {
  const [casesPath, outdir, contentDir] = argv;
  if (!casesPath || !outdir || !contentDir) {
    fail('usage: npx tsx scripts/export-sessions.ts <cases.json> <outdir> <content dir>');
  }
  const graphParsed = graphSchema.safeParse(readJson(join(contentDir, 'graph.json')));
  if (!graphParsed.success) fail(`invalid graph: ${graphParsed.error.message}`);
  const graph = graphParsed.data;
  const cases = readJson(casesPath) as SessionCase[];
  mkdirSync(outdir, { recursive: true });
  for (const c of cases) {
    const bank = new Map<string, BankQuestion[]>();
    for (const cid of selectConcepts(graph, c.start)) {
      const parsed = bankSchema.safeParse(readJson(join(contentDir, 'bank', `${cid}.json`)));
      if (!parsed.success) fail(`invalid bank file ${cid}`);
      bank.set(cid, parsed.data.questions);
    }
    const content = sessionContent(graph, bank, c.start, { seed: c.seed, classLang: c.class_lang });
    writeFileSync(join(outdir, `${c.id}.session.json`), `${JSON.stringify(content, null, 2)}\n`);
    if (content === null) continue;
    const entry = content.entries[0];
    if (!entry) fail(`${c.id}: no entry`);
    const prior = priorFor(c.suspects, content);
    const sim = simulateLearner(
      content,
      {
        entryId: entry.id,
        thinkLang: c.think_lang,
        classLang: c.class_lang,
        seed: c.seed,
        ...(prior ? { prior } : {}),
      },
      { root: c.learner.root, langBarrier: c.learner.lang_barrier },
    );
    const d = sim.diagnosis;
    const trace = {
      seed: c.seed,
      entry_id: entry.id,
      think_lang: c.think_lang,
      class_lang: c.class_lang,
      learner: c.learner,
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
    };
    writeFileSync(join(outdir, `${c.id}.json`), `${JSON.stringify(trace, null, 2)}\n`);
  }
  console.log(`export-sessions: wrote ${cases.length} cases to ${outdir}`);
}

main(process.argv.slice(2));
