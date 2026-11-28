// Types for the shared content contract. Source of truth: docs/DECISIONS.md → "Data contract"
// and docs/BUILD_PLAN.md section 1.1. Keep in sync with content/schema.json and ./schema.ts.

/** Language code (BCP-47) → text. Text may contain inline LaTeX between `$…$`. */
export type LocalizedText = Partial<Record<string, string>>;

export type AnswerType = 'integer' | 'decimal' | 'fraction';
export type TranslationStatus = 'human' | 'reviewed' | 'machine';

/**
 * Where an item comes from (v2 content, contract section 4). Optional in the type: the
 * validator requires it on v2 content, older content has none.
 */
export interface Source {
  /** e.g. "Illustrative Mathematics, Grade 7, Unit 8, Lesson 5, Practice Problem 2". */
  name: string;
  url?: string;
  /** Exact licence, e.g. "CC BY 4.0". */
  license: string;
  attribution?: string;
  /** Standard code, e.g. "7.SP.C.7" (required on concepts). */
  code?: string;
  /** Official standard text (concepts). Shown as "what this step means". */
  statement?: string;
  /** True if anything was changed from the source. */
  adapted?: boolean;
  /** What was changed, or how the answer was obtained. */
  note?: string;
}

export interface Concept {
  id: string;
  layer: number;
  prereqs: string[];
  name: LocalizedText;
  /** v2: the official standard text (en = source.statement, verbatim) and its translations. */
  statement?: LocalizedText;
  /** Covers name and statement. */
  translation_status?: Partial<Record<string, TranslationStatus>>;
  source?: Source;
}

export interface KeyTerm {
  id: string;
  text: LocalizedText;
}

export interface Mistake {
  answer: string;
  misconception: string;
}

export interface Question {
  id: string;
  concept: string;
  answer: string;
  answer_type: AnswerType;
  text: LocalizedText;
  key_terms: KeyTerm[];
  mistakes: Mistake[];
  translation_status: Partial<Record<string, TranslationStatus>>;
  source?: Source;
}

export interface Entry {
  id: string;
  persona: string;
  concept: string;
  class_language: string;
  text: LocalizedText;
  /** The entry problem's correct answer, for the retry (always together with answer_type). */
  answer?: string;
  answer_type?: AnswerType;
  /** A failed answer shown on the entry screen. */
  attempt?: string;
  key_terms?: KeyTerm[];
  translation_status?: Partial<Record<string, TranslationStatus>>;
  source?: Source;
}

export interface RepairStep {
  title: LocalizedText;
  worked_example: LocalizedText;
  /** Question ids. */
  exercises: string[];
}

export interface Repair {
  concept: string;
  steps: RepairStep[];
}

/** A covered topic (contract 7b): how learners may name an entry's topic. */
export interface Topic {
  entry_id: string;
  /** Short topic title per language. */
  title: LocalizedText;
  /** Search aliases per language. */
  aliases: Partial<Record<string, string[]>>;
  /** Covers title and aliases. */
  translation_status?: Partial<Record<string, TranslationStatus>>;
}

export interface Content {
  version: string;
  concepts: Concept[];
  questions: Question[];
  entries: Entry[];
  repairs: Repair[];
  /** Optional (v2): covered topics for the topic search, in display order. */
  topics?: Topic[];
}
