// Types for the shared content contract. Source of truth: docs/DECISIONS.md → "Data contract"
// and docs/BUILD_PLAN.md section 1.1. Keep in sync with content/schema.json and ./schema.ts.

/** Language code (BCP-47) → text. Text may contain inline LaTeX between `$…$`. */
export type LocalizedText = Partial<Record<string, string>>;

export type AnswerType = 'integer' | 'decimal' | 'fraction';
export type TranslationStatus = 'human' | 'reviewed' | 'machine';

export interface Concept {
  id: string;
  layer: number;
  prereqs: string[];
  name: LocalizedText;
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
}

export interface Entry {
  id: string;
  persona: string;
  concept: string;
  class_language: string;
  text: LocalizedText;
  /** Optional; entry key terms count as blocking words when there is a language barrier. */
  key_terms?: KeyTerm[];
  /** Optional in the data contract; v2 entries have one. */
  answer?: string;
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

export interface Content {
  version: string;
  concepts: Concept[];
  questions: Question[];
  entries: Entry[];
  repairs: Repair[];
}
