import { afterEach, describe, expect, it, vi } from 'vitest';
import { createTranslator, TIMEOUT_MS } from './translate';

function okBody(questionId: string, lang: string, text = `t:${questionId}`) {
  return {
    question_id: questionId,
    lang,
    text,
    key_terms: [{ id: 'kt_sum', text: 'مجموع' }],
    translation_status: 'machine',
    cached: false,
  };
}

const json = (body: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));

function memoryStorage(): Storage {
  const map = new Map<string, string>();
  return {
    get length() {
      return map.size;
    },
    clear: () => {
      map.clear();
    },
    getItem: (k) => map.get(k) ?? null,
    key: (i) => [...map.keys()][i] ?? null,
    removeItem: (k) => {
      map.delete(k);
    },
    setItem: (k, v) => {
      map.set(k, v);
    },
  };
}

type FetchArgs = Parameters<typeof fetch>;
const bodyText = (init?: FetchArgs[1]) => (typeof init?.body === 'string' ? init.body : '');

afterEach(() => {
  vi.useRealTimers();
});

describe('createTranslator', () => {
  it('does nothing without a base URL', async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    const tr = createTranslator({ baseUrl: '', fetchImpl, storage: memoryStorage() });
    expect(tr.enabled).toBe(false);
    expect(await tr.translate('frac_add_1', 'ar')).toBeNull();
    expect(await tr.prefetch(['frac_add_1'], 'ar')).toEqual([]);
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it('posts the contract body and returns the translation', async () => {
    const fetchImpl = vi.fn<typeof fetch>(() => json(okBody('frac_add_1', 'ar')));
    const tr = createTranslator({ baseUrl: 'https://api.test/', fetchImpl, storage: null });
    const t = await tr.translate('frac_add_1', 'ar');
    expect(t).toEqual({
      questionId: 'frac_add_1',
      lang: 'ar',
      text: 't:frac_add_1',
      keyTerms: [{ id: 'kt_sum', text: 'مجموع' }],
      status: 'machine',
    });
    const [url, init] = fetchImpl.mock.calls[0] ?? [];
    expect(url).toBe('https://api.test/translate');
    expect(init?.method).toBe('POST');
    expect(JSON.parse(bodyText(init))).toEqual({ question_id: 'frac_add_1', lang: 'ar' });
    expect(init?.signal).toBeInstanceOf(AbortSignal);
  });

  it('serves the second call from the localStorage cache, also across instances', async () => {
    const storage = memoryStorage();
    const fetchImpl = vi.fn(() => json(okBody('q1', 'uk')));
    const a = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage });
    await a.translate('q1', 'uk');
    expect(await a.translate('q1', 'uk')).not.toBeNull();
    expect(fetchImpl).toHaveBeenCalledTimes(1);

    const b = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage });
    expect(b.cached('q1', 'uk')?.text).toBe('t:q1');
    expect(await b.translate('q1', 'uk')).not.toBeNull();
    expect(fetchImpl).toHaveBeenCalledTimes(1);
  });

  it('shares one request for concurrent calls of the same id', async () => {
    const fetchImpl = vi.fn(() => json(okBody('q1', 'uk')));
    const tr = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage: null });
    await Promise.all([tr.translate('q1', 'uk'), tr.translate('q1', 'uk')]);
    expect(fetchImpl).toHaveBeenCalledTimes(1);
  });

  it('times out after TIMEOUT_MS (25 s) and falls back quietly', async () => {
    vi.useFakeTimers();
    const fetchImpl = vi.fn(
      (_url: FetchArgs[0], init?: FetchArgs[1]) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => {
            reject(new DOMException('aborted', 'AbortError'));
          });
        }),
    );
    const tr = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage: null });
    const p = tr.translate('q1', 'uk');
    expect(TIMEOUT_MS).toBe(25000);
    await vi.advanceTimersByTimeAsync(TIMEOUT_MS - 1);
    expect(fetchImpl.mock.calls[0]?.[1]?.signal?.aborted).toBe(false);
    await vi.advanceTimersByTimeAsync(1);
    expect(await p).toBeNull();
    expect(tr.cached('q1', 'uk')).toBeNull();
  });

  it('runs at most 4 requests at once', async () => {
    let active = 0;
    let peak = 0;
    const release: (() => void)[] = [];
    const fetchImpl = vi.fn((_url: FetchArgs[0], init?: FetchArgs[1]) => {
      active += 1;
      peak = Math.max(peak, active);
      const body = JSON.parse(bodyText(init)) as { question_id: string; lang: string };
      return new Promise<Response>((resolve) => {
        release.push(() => {
          active -= 1;
          resolve(new Response(JSON.stringify(okBody(body.question_id, body.lang))));
        });
      });
    });
    const tr = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage: null });
    const ids = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j'];
    const all = tr.prefetch(ids, 'ar');
    // Release the running batch, let the queue refill, repeat until every id was fetched.
    for (let round = 0; round < 20; round++) {
      if (fetchImpl.mock.calls.length === ids.length && release.length === 0) break;
      await Promise.resolve();
      await new Promise((r) => setTimeout(r, 0));
      expect(active).toBeLessThanOrEqual(4);
      release.splice(0).forEach((r) => {
        r();
      });
    }
    expect(await all).toEqual(ids);
    expect(peak).toBe(4);
    expect(fetchImpl).toHaveBeenCalledTimes(10);
  });

  it.each([
    ['HTTP 503', () => json({ detail: 'down' }, 503)],
    ['HTTP 429', () => json({ detail: 'slow down' }, 429)],
    ['network error', () => Promise.reject(new TypeError('Failed to fetch'))],
    ['bad JSON', () => Promise.resolve(new Response('<html>'))],
    ['wrong shape', () => json({ text: 42 })],
    ['mismatched id', () => json(okBody('other', 'ar'))],
  ])('returns null on %s and does not cache it', async (_name, impl) => {
    const storage = memoryStorage();
    const fetchImpl = vi.fn(impl);
    const tr = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage });
    await expect(tr.translate('frac_add_1', 'ar')).resolves.toBeNull();
    expect(storage.length).toBe(0);
    // Not retried in the same page load.
    await tr.translate('frac_add_1', 'ar');
    expect(fetchImpl).toHaveBeenCalledTimes(1);
  });

  it('prefetch returns only the ids that succeeded', async () => {
    const fetchImpl = vi.fn((_url: FetchArgs[0], init?: FetchArgs[1]) => {
      const body = JSON.parse(bodyText(init)) as { question_id: string; lang: string };
      return body.question_id === 'bad' ? json({}, 422) : json(okBody(body.question_id, body.lang));
    });
    const tr = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage: null });
    expect(await tr.prefetch(['a', 'bad', 'b', 'a'], 'ar')).toEqual(['a', 'b']);
  });

  it('reports each id as it settles: a slow and a failing id do not hold back the others', async () => {
    let releaseSlow: (() => void) | undefined;
    const fetchImpl = vi.fn((_url: FetchArgs[0], init?: FetchArgs[1]) => {
      const body = JSON.parse(bodyText(init)) as { question_id: string; lang: string };
      if (body.question_id === 'bad') return json({ detail: 'down' }, 503);
      if (body.question_id === 'slow') {
        return new Promise<Response>((resolve) => {
          releaseSlow = () => {
            resolve(new Response(JSON.stringify(okBody('slow', body.lang))));
          };
        });
      }
      return json(okBody(body.question_id, body.lang));
    });
    const tr = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage: null });
    const seen: [string, boolean][] = [];
    const all = tr.prefetch(['slow', 'a', 'bad', 'b'], 'ar', (id, t) => {
      seen.push([id, t !== null]);
    });
    await vi.waitFor(() => {
      expect(seen).toHaveLength(3);
    });
    expect(seen).toEqual(
      expect.arrayContaining([
        ['a', true],
        ['bad', false],
        ['b', true],
      ]),
    );
    expect(tr.settled('a', 'ar')).toBe(true);
    expect(tr.settled('bad', 'ar')).toBe(true); // failed: not retried, so nothing to wait for
    expect(tr.settled('slow', 'ar')).toBe(false);

    releaseSlow?.();
    expect(await all).toEqual(['slow', 'a', 'b']);
    expect(seen.at(-1)).toEqual(['slow', true]);
    expect(tr.settled('slow', 'ar')).toBe(true);
  });

  it('keeps going when the per-id callback throws', async () => {
    const fetchImpl = vi.fn((_url: FetchArgs[0], init?: FetchArgs[1]) => {
      const body = JSON.parse(bodyText(init)) as { question_id: string; lang: string };
      return json(okBody(body.question_id, body.lang));
    });
    const tr = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage: null });
    const all = tr.prefetch(['a', 'b'], 'ar', () => {
      throw new Error('boom');
    });
    expect(await all).toEqual(['a', 'b']);
  });

  it('is settled without a request when translation is off or the code is invalid', () => {
    const fetchImpl = vi.fn<typeof fetch>();
    expect(createTranslator({ baseUrl: '', fetchImpl, storage: null }).settled('q', 'ar')).toBe(
      true,
    );
    const on = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage: null });
    expect(on.settled('q', 'AR')).toBe(true);
    expect(on.settled('q', 'ar')).toBe(false);
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it('ignores a cached translation whose source text changed, and old v1 keys', async () => {
    const storage = memoryStorage();
    const fetchImpl = vi.fn((_url: FetchArgs[0], init?: FetchArgs[1]) => {
      const body = JSON.parse(bodyText(init)) as { question_id: string; lang: string };
      return json(okBody(body.question_id, body.lang, `t${String(fetchImpl.mock.calls.length)}`));
    });
    const old = createTranslator({
      baseUrl: 'https://api.test',
      fetchImpl,
      storage,
      sourceTags: new Map([['q1', 'aaaa1111']]),
    });
    expect((await old.translate('q1', 'uk'))?.text).toBe('t1');
    expect([...Array(storage.length).keys()].map((i) => storage.key(i))).toEqual([
      'edurism.translation.v2:uk:q1:aaaa1111',
    ]);

    // The content changed: a new tag for q1. The stored text must not be used.
    const fresh = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage });
    fresh.setSourceTags(new Map([['q1', 'bbbb2222']]));
    expect(fresh.cached('q1', 'uk')).toBeNull();
    expect((await fresh.translate('q1', 'uk'))?.text).toBe('t2');
    expect(fetchImpl).toHaveBeenCalledTimes(2);

    // A v1 entry from before this change is never read (and does not break anything).
    storage.setItem(
      'edurism.translation.v1:uk:q2',
      JSON.stringify({
        questionId: 'q2',
        lang: 'uk',
        text: 'stale',
        keyTerms: [],
        status: 'machine',
      }),
    );
    expect(fresh.cached('q2', 'uk')).toBeNull();
  });

  it('skips invalid language codes without a request', async () => {
    const fetchImpl = vi.fn(() => json(okBody('q1', 'AR')));
    const tr = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage: null });
    for (const bad of ['AR', 'de-at', 'uk-x1', 'uk-pirate', `uk-${'a'.repeat(30)}`]) {
      expect(await tr.translate('q1', bad)).toBeNull();
    }
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it('accepts the same language tags as the backend', () => {
    const fetchImpl = vi.fn<typeof fetch>();
    const tr = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage: null });
    for (const ok of ['de', 'de-AT', 'sr-Latn', 'zh-Hant-TW', 'es-419', 'ckb']) {
      expect(tr.settled('q1', ok)).toBe(false);
    }
  });

  it('survives a throwing storage', async () => {
    const broken = memoryStorage();
    broken.getItem = () => {
      throw new Error('blocked');
    };
    broken.setItem = () => {
      throw new Error('blocked');
    };
    const fetchImpl = vi.fn(() => json(okBody('q1', 'ar')));
    const tr = createTranslator({ baseUrl: 'https://api.test', fetchImpl, storage: broken });
    expect((await tr.translate('q1', 'ar'))?.text).toBe('t:q1');
    expect(tr.cached('q1', 'ar')?.text).toBe('t:q1');
  });
});
