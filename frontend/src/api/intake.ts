// Client for the problem intake: the learner types the exercise they're stuck on, in their own
// words, and the backend turns it into a starting point for the diagnosis.
//
// TODO(backend): the endpoint doesn't exist yet. Agree on the contract with the backend team and
// record it in docs/DECISIONS.md ("Data contract") before wiring it for real. Proposed shape:
//
//   POST {VITE_API_BASE_URL}/intake
//   { "problem": "<free text, any language>", "think_lang": "tr", "class_lang": "de" }
//   → 200 { "entry_id": "entry_derivative" }            // an existing entry in content.json
//   → 200 { "entry": { ...Entry } }                       // or a new entry built for this problem
//   → 422 { "reason": "no_topic" | "too_vague" }          // nothing to start from
//
// Rules that still hold for whatever the backend does (CLAUDE.md):
// - This runs BEFORE the diagnosis. No AI calls happen during the diagnosis itself.
// - Any AI output (a generated entry) must be validated server-side before it reaches us.
// - The problem text is not stored by the frontend beyond this tab's session (no accounts).
import { z } from 'zod';

export interface IntakeRequest {
  problem: string;
  thinkLang: string;
  classLang: string;
}

export type IntakeResult =
  /** The backend matched the problem to an entry we already have. */
  | { status: 'matched'; entryId: string }
  /** The backend couldn't find a starting point; `reason` is shown as plain guidance. */
  | { status: 'unclear'; reason: 'no_topic' | 'too_vague' }
  /** No backend configured, network error, or the endpoint isn't there yet. */
  | { status: 'unavailable' };

const TIMEOUT_MS = 15000;

const matchedSchema = z.object({ entry_id: z.string().min(1) });
const unclearSchema = z.object({ reason: z.enum(['no_topic', 'too_vague']) });

export async function submitProblem(
  req: IntakeRequest,
  {
    baseUrl = import.meta.env.VITE_API_BASE_URL ?? '',
    fetchImpl = globalThis.fetch,
  }: { baseUrl?: string; fetchImpl?: typeof fetch } = {},
): Promise<IntakeResult> {
  // TODO(backend): remove this early return once POST /intake is deployed.
  if (baseUrl === '' || import.meta.env.VITE_INTAKE_ENABLED !== '1') {
    return { status: 'unavailable' };
  }

  const controller = new AbortController();
  const timer = setTimeout(() => {
    controller.abort();
  }, TIMEOUT_MS);
  try {
    const res = await fetchImpl(`${baseUrl.replace(/\/$/, '')}/intake`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        problem: req.problem,
        think_lang: req.thinkLang,
        class_lang: req.classLang,
      }),
      signal: controller.signal,
    });
    const body: unknown = await res.json().catch(() => null);
    if (res.ok) {
      const matched = matchedSchema.safeParse(body);
      if (matched.success) return { status: 'matched', entryId: matched.data.entry_id };
      // TODO(backend): handle `{ entry: {...} }` (a generated entry). It needs a way to add an
      // entry to the loaded content (ContentProvider) so the engine can start from it.
      return { status: 'unavailable' };
    }
    if (res.status === 422) {
      const unclear = unclearSchema.safeParse(body);
      if (unclear.success) return { status: 'unclear', reason: unclear.data.reason };
    }
    return { status: 'unavailable' };
  } catch {
    return { status: 'unavailable' };
  } finally {
    clearTimeout(timer);
  }
}
