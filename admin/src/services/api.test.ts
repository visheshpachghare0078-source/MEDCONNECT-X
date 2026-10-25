import { afterEach, describe, expect, it, vi } from 'vitest';
import { api } from './api';

afterEach(() => vi.unstubAllGlobals());

describe('api error messages', () => {
  it('includes the HTTP status when the server returns an unexpected body', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: false,
      status: 502,
      json: async () => '<html>proxy failure</html>',
    }));

    await expect(api('/health')).rejects.toThrow('HTTP 502');
  });

  it('shows validation messages without reflecting submitted values', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: false,
      status: 422,
      json: async () => ({
        detail: [{ loc: ['body', 'email'], msg: 'Invalid email', input: 'private-value' }],
      }),
    }));

    const error = await api('/login', { method: 'POST', body: { email: 'private-value' } })
      .catch((reason: unknown) => reason);
    expect(error).toBeInstanceOf(Error);
    expect((error as Error).message).toContain('email: Invalid email');
    expect((error as Error).message).not.toContain('private-value');
  });
});
