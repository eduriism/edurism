// zod mirror of content/schema.json (hand-written). The annotation keeps it in step with ./types.ts.
import { z } from 'zod';
import type { Content } from './types';

const id = z.string().min(1);
const localizedText = z.record(z.string(), z.string());
const translationStatus = z.enum(['human', 'reviewed', 'machine']);

export const contentSchema: z.ZodType<Content> = z.object({
  version: z.string().min(1),
  concepts: z.array(
    z.object({
      id,
      layer: z.number().int().min(0),
      prereqs: z.array(id),
      name: localizedText,
    }),
  ),
  questions: z.array(
    z.object({
      id,
      concept: id,
      answer: z.string().min(1),
      answer_type: z.enum(['integer', 'decimal', 'fraction']),
      text: localizedText,
      key_terms: z.array(z.object({ id, text: localizedText })).default([]),
      mistakes: z.array(z.object({ answer: z.string().min(1), misconception: id })).default([]),
      translation_status: z.record(z.string(), translationStatus),
    }),
  ),
  entries: z.array(
    z.object({
      id,
      persona: id,
      concept: id,
      class_language: z.string().min(2),
      text: localizedText,
      // Optional in the data contract; v2 entries carry them and they count as blocking words.
      key_terms: z.array(z.object({ id, text: localizedText })).optional(),
      // Optional in the data contract (v2 entries have one). Part of the translation cache tag.
      answer: z.string().min(1).optional(),
    }),
  ),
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
