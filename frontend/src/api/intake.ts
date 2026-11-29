// Client for POST /intake: the learner's problem (or what they struggle with) is placed in the
// concept graph by the backend (one AI step, before the diagnosis; never during it).
//
//   POST {VITE_API_BASE_URL}/intake  {"text", "answer"?, "level"?}
//   200 {"status": "ok" | "not_covered" | "not_math" | "too_vague", "concept_id", "area_id",
//        "level", "confidence", "suspects", "alternatives"}
//
// Off (no network) when VITE_API_BASE_URL is unset: the start screen then offers the map.
// Every id in the answer is checked against the graph again by the caller.
import { z } from 'zod';
import type { Level } from '../content/graph';

export interface IntakeRequest {
  text: string;
  answer?: string;
  level?: Level;
}

const placementSchema = z.object({
  status: z.enum(['ok', 'not_covered', 'not_math', 'too_vague']),
  concept_id: z.string().nullable(),
  area_id: z.string().nullable(),
  level: z.string().nullable(),
  confidence: z.enum(['high', 'medium', 'low']),
  suspects: z.array(z.string()),
  alternatives: z.array(z.string()),
});

export type Placement = z.infer<typeof placementSchema>;

export type IntakeResult =
  | { kind: 'placed'; placement: Placement }
  | { kind: 'unavailable' } // no API configured, intake switched off, or the service failed
  | { kind: 'busy' }; // 429

export const INTAKE_TIMEOUT_MS = 25_000;

const baseUrl = (): string => (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '');

export const intakeEnabled = (): boolean => baseUrl() !== '';

export async function placeProblem(
  req: IntakeRequest,
  fetchImpl: typeof fetch = fetch,
): Promise<IntakeResult> {
  const base = baseUrl();
  if (base === '') return { kind: 'unavailable' };
  const controller = new AbortController();
  const timer = setTimeout(() => {
    controller.abort();
  }, INTAKE_TIMEOUT_MS);
  try {
    const body: Record<string, string> = { text: req.text };
    if (req.answer && req.answer.trim() !== '') body.answer = req.answer.trim();
    if (req.level) body.level = req.level;
    const res = await fetchImpl(`${base}/intake`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    if (res.status === 429) return { kind: 'busy' };
    if (!res.ok) return { kind: 'unavailable' };
    const parsed = placementSchema.safeParse(await res.json());
    return parsed.success ? { kind: 'placed', placement: parsed.data } : { kind: 'unavailable' };
  } catch {
    return { kind: 'unavailable' };
  } finally {
    clearTimeout(timer);
  }
}
