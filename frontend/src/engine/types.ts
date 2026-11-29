// Engine API: docs/BUILD_PLAN.md section 1.3. The Python engine mirrors this in snake_case.
import type { Content } from '../content/types';

export type AskLang = 'class' | 'think';
export interface Ask {
  questionId: string;
  lang: AskLang;
}

export interface Diagnosis {
  /** 'unknown': no question could be asked, so nothing is claimed (no root, no barrier). */
  outcome: 'concept' | 'language' | 'none' | 'unknown';
  root: string | null; // concept id, null when no math gap
  languageBarrier: boolean;
  confidence: number; // posterior of the top hypothesis
  pLanguageBarrier: number; // marginal probability
  mastered: string[]; // concept ids mastered under the top hypothesis
  blockingTermIds: string[]; // key_term ids
  questionsAsked: number;
}

export interface Engine {
  next(): Ask | null; // null once stopped
  answer(ask: Ask, correct: boolean): void;
  posterior(): ReadonlyMap<string, number>;
  history(): ReadonlyArray<{ ask: Ask; correct: boolean }>;
  done(): boolean;
  result(): Diagnosis;
}

export interface EngineOptions {
  entryId: string;
  thinkLang: string; // BCP-47
  classLang: string; // BCP-47
  seed: number; // demo seed: 2026
  hasText?: (questionId: string, lang: string) => boolean; // includes cached translations
  /** Prior weight per root concept id (intake's suspects); unlisted roots weigh 1. */
  prior?: Readonly<Record<string, number>>;
}

export type CreateEngine = (content: Content, opts: EngineOptions) => Engine;
