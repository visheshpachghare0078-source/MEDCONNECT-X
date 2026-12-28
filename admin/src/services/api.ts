const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1').replace(/\/$/, '');

export function getApiBaseUrl(): string {
  return API_BASE;
}

export async function api<T>(
  path: string,
  options: { method?: string; token?: string; body?: unknown } = {},
): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: options.method ?? 'GET',
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(options.token ? { Authorization: `Bearer ${options.token}` } : {}),
    },
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const detail: unknown = payload && typeof payload === 'object' ? payload.detail : null;
    if (typeof detail === 'string' && detail.trim()) throw new Error(detail);
    if (Array.isArray(detail)) {
      const issues = detail.flatMap((issue: unknown) => {
        if (!issue || typeof issue !== 'object') return [];
        const message = 'msg' in issue && typeof issue.msg === 'string' ? issue.msg : '';
        const location = 'loc' in issue && Array.isArray(issue.loc) ? issue.loc : [];
        if (!message.trim()) return [];
        const field = location.length ? String(location[location.length - 1]) : '';
        return [field ? `${field}: ${message}` : message];
      });
      if (issues.length) throw new Error(issues.join('\n'));
    }
    throw new Error(`The request failed (HTTP ${response.status}). Please try again.`);
  }
  return payload as T;
}
