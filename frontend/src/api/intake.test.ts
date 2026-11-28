import { describe, expect, it, vi } from 'vitest';
import { submitProblem } from './intake';

const req = { problem: 'Differentiate x/(x+1)', thinkLang: 'tr', classLang: 'de' };

describe('submitProblem', () => {
  it('is unavailable without a backend and never calls the network', async () => {
    const fetchImpl = vi.fn();
    expect(await submitProblem(req, { baseUrl: '', fetchImpl })).toEqual({
      status: 'unavailable',
    });
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it('is unavailable while the intake flag is off, even with a base URL', async () => {
    const fetchImpl = vi.fn();
    expect(await submitProblem(req, { baseUrl: 'https://api.test', fetchImpl })).toEqual({
      status: 'unavailable',
    });
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  describe('with the intake flag on', () => {
    it('maps a matched entry and an unclear problem', async () => {
      vi.stubEnv('VITE_INTAKE_ENABLED', '1');
      const ok = vi.fn(() =>
        Promise.resolve(new Response(JSON.stringify({ entry_id: 'entry_derivative' }))),
      );
      expect(await submitProblem(req, { baseUrl: 'https://api.test/', fetchImpl: ok })).toEqual({
        status: 'matched',
        entryId: 'entry_derivative',
      });
      expect(ok).toHaveBeenCalledWith('https://api.test/intake', expect.anything());

      const vague = vi.fn(() =>
        Promise.resolve(new Response(JSON.stringify({ reason: 'too_vague' }), { status: 422 })),
      );
      expect(await submitProblem(req, { baseUrl: 'https://api.test', fetchImpl: vague })).toEqual({
        status: 'unclear',
        reason: 'too_vague',
      });

      const down = vi.fn(() => Promise.reject(new Error('offline')));
      expect(await submitProblem(req, { baseUrl: 'https://api.test', fetchImpl: down })).toEqual({
        status: 'unavailable',
      });
      vi.unstubAllEnvs();
    });
  });
});
