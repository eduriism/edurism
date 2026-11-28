// zod mirror of content/schema.json (hand-written). The annotation keeps it in step with ./types.ts.
import { z } from 'zod';
import type { Content } from './types';

const id = z.string().min(1);
const localizedText = z.record(z.string(), z.string());
const translationStatus = z.enum(['human', 'reviewed', 'machine']);
const answerType = z.enum(['integer', 'decimal', 'fraction']);
const keyTerm = z.object({ id, text: localizedText });
const source = z.object({
  name: z.string().min(1),
  url: z.string().optional(),
  license: z.string().min(1),
  attribution: z.string().optional(),
  code: z.string().optional(),
  statement: z.string().optional(),
  adapted: z.boolean().optional(),
  note: z.string().optional(),
});

export const contentSchema: z.ZodType<Content> = z.object({
  version: z.string().min(1),
  concepts: z.array(
    z.object({
      id,
      layer: z.number().int().min(0),
      prereqs: z.array(id),
      name: localizedText,
      statement: localizedText.optional(),
      translation_status: z.record(z.string(), translationStatus).optional(),
      source: source.optional(),
    }),
  ),
  questions: z.array(
    z.object({
      id,
      concept: id,
      answer: z.string().min(1),
      answer_type: answerType,
      text: localizedText,
      key_terms: z.array(keyTerm).default([]),
      mistakes: z.array(z.object({ answer: z.string().min(1), misconception: id })).default([]),
      translation_status: z.record(z.string(), translationStatus),
      source: source.optional(),
    }),
  ),
  entries: z.array(
    z.object({
      id,
      persona: id,
      concept: id,
      class_language: z.string().min(2),
      text: localizedText,
      answer: z.string().min(1).optional(),
      answer_type: answerType.optional(),
      attempt: z.string().min(1).optional(),
      key_terms: z.array(keyTerm).optional(),
      translation_status: z.record(z.string(), translationStatus).optional(),
      source: source.optional(),
    }),
  ),
  topics: z
    .array(
      z.object({
        entry_id: id,
        title: localizedText,
        aliases: z.record(z.string(), z.array(z.string())),
        translation_status: z.record(z.string(), translationStatus).optional(),
      }),
    )
    .optional(),
  repairs: z.array(
    z.object({
      concept: id,
      steps: z.array(
        z.object({
          title: localizedText,
          worked_example: localizedText,
          exercises: z.array(id),
        }),
      ),
    }),
  ),
});
