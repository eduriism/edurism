// Client for `POST /translate` (docs/BUILD_PLAN.md 1.5). This is the only learner-triggered
// AI call: it runs after onboarding, never during a diagnosis, and every result is cached in
// localStorage. Any failure is quiet: the caller gets `null` and keeps the class language.
import { z } from 'zod';

export interface Translation {
  questionId: string;
  lang: string;
  text: string;
  keyTerms: { id: string; text: string }[];
  status: 'human' | 'reviewed' | 'machine';
}

export interface TranslatorOptions {
  /** Backend base URL. Empty: the translator does nothing and always returns null. */
  baseUrl: string;
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
  maxConcurrent?: number;
  /** Defaults to window.localStorage when available. */
  storage?: Storage | null;
}

export interface Translator {
  /** Cached translation or null. Synchronous, no network. */
  cached(questionId: string, lang: string): Translation | null;
  /** Cached or fetched translation; null on any error or when translation is off. */
  translate(questionId: string, lang: string): Promise<Translation | null>;
  /** Translates all ids; resolves to the ids that have a translation (cached or new). */
  prefetch(questionIds: readonly string[], lang: string): Promise<string[]>;
  /** True when a base URL is configured. */
  readonly enabled: boolean;
}

export const TIMEOUT_MS = 8000;
export const MAX_CONCURRENT = 4;
const CACHE_PREFIX = 'edurism.translation.v1:';
const LANG_RE = /^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$/;

const responseSchema = z.object({
  question_id: z.string(),
  lang: z.string(),
  text: z.string().min(1),
  key_terms: z.array(z.object({ id: z.string(), text: z.string() })).default([]),
  translation_status: z.enum(['human', 'reviewed', 'machine']).default('machine'),
});

const cachedSchema = z.object({
  questionId: z.string(),
  lang: z.string(),
  text: z.string().min(1),
  keyTerms: z.array(z.object({ id: z.string(), text: z.string() })),
  status: z.enum(['human', 'reviewed', 'machine']),
});

function defaultStorage(): Storage | null {
  try {
    return typeof window === 'undefined' ? null : window.localStorage;
  } catch {
    return null;
  }
}

export function createTranslator(options: TranslatorOptions): Translator {
  const baseUrl = options.baseUrl.trim().replace(/\/+$/, '');
  const fetchImpl = options.fetchImpl ?? ((...args: Parameters<typeof fetch>) => fetch(...args));
  const timeoutMs = options.timeoutMs ?? TIMEOUT_MS;
  const maxConcurrent = Math.max(1, options.maxConcurrent ?? MAX_CONCURRENT);
  const storage = options.storage === undefined ? defaultStorage() : options.storage;

  const memory = new Map<string, Translation>();
  const pending = new Map<string, Promise<Translation | null>>();
  // Failed ids are not retried during this page load (no retry storms on a throttled backend).
  const failed = new Set<string>();
  let running = 0;
  const queue: (() => void)[] = [];

  const keyOf = (id: string, lang: string) => `${CACHE_PREFIX}${lang}:${id}`;

  function cached(questionId: string, lang: string): Translation | null {
    const key = keyOf(questionId, lang);
    const hit = memory.get(key);
    if (hit) return hit;
    try {
      const raw = storage?.getItem(key);
      if (raw === null || raw === undefined) return null;
      const parsed = cachedSchema.safeParse(JSON.parse(raw));
      if (!parsed.success) return null;
      memory.set(key, parsed.data);
      return parsed.data;
    } catch {
      return null;
    }
  }

  function store(t: Translation): void {
    const key = keyOf(t.questionId, t.lang);
    memory.set(key, t);
    try {
      storage?.setItem(key, JSON.stringify(t));
    } catch {
      // Storage full or blocked: the translation still works for this page load.
    }
  }

  async function withSlot<T>(task: () => Promise<T>): Promise<T> {
    if (running >= maxConcurrent) {
      await new Promise<void>((resolve) => queue.push(resolve));
    }
    running += 1;
    try {
      return await task();
    } finally {
      running -= 1;
      queue.shift()?.();
    }
  }

  async function request(questionId: string, lang: string): Promise<Translation | null> {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      controller.abort();
    }, timeoutMs);
    try {
      const res = await fetchImpl(`${baseUrl}/translate`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ question_id: questionId, lang }),
        signal: controller.signal,
      });
      if (!res.ok) return null;
      const parsed = responseSchema.safeParse(await res.json());
      if (!parsed.success) return null;
      const d = parsed.data;
      if (d.question_id !== questionId || d.lang !== lang) return null;
      return {
        questionId,
        lang,
        text: d.text,
        keyTerms: d.key_terms,
        status: d.translation_status,
      };
    } catch {
      return null; // network error, abort (timeout) or bad JSON
    } finally {
      clearTimeout(timer);
    }
  }

  function translate(questionId: string, lang: string): Promise<Translation | null> {
    if (baseUrl === '' || !LANG_RE.test(lang)) return Promise.resolve(null);
    const hit = cached(questionId, lang);
    if (hit) return Promise.resolve(hit);
    const key = keyOf(questionId, lang);
    if (failed.has(key)) return Promise.resolve(null);
    const inFlight = pending.get(key);
    if (inFlight) return inFlight;
    const p = withSlot(() => request(questionId, lang))
      .then((t) => {
        if (t) store(t);
        else failed.add(key);
        return t;
      })
      .catch(() => null)
      .finally(() => {
        pending.delete(key);
      });
    pending.set(key, p);
    return p;
  }

  async function prefetch(questionIds: readonly string[], lang: string): Promise<string[]> {
    const unique = [...new Set(questionIds)];
    const results = await Promise.all(unique.map((id) => translate(id, lang)));
    return unique.filter((_, i) => results[i] !== null);
  }

  return { cached, translate, prefetch, enabled: baseUrl !== '' };
}

/** App-wide translator. Off (no network at all) when VITE_API_BASE_URL is unset. */
export const translator: Translator = createTranslator({
  baseUrl: import.meta.env.VITE_API_BASE_URL ?? '',
});
