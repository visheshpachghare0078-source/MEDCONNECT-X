import { StrictMode, useEffect, useState, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';

type AdminUser = { id: string; email: string; full_name: string; role: string };
type Session = { accessToken: string; user: AdminUser };
type Verification = {
  id: string;
  doctor_id: string;
  doctor_name: string;
  doctor_email: string;
  specialty: string;
  license_number: string;
  issuing_region: string;
  status: 'pending' | 'approved' | 'rejected';
  submitted_at: string;
  reviewed_at: string | null;
  reviewer_note: string | null;
};
type QueueFilter = 'pending' | 'approved' | 'rejected';
type DashboardPage = 'verification' | 'audit';
type AuditEvent = {
  id: string;
  actor_user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  occurred_at: string;
};
type AuditFilters = {
  actor_user_id: string;
  action: string;
  resource_type: string;
  occurred_after: string;
  occurred_before: string;
};

const AUDIT_PAGE_SIZE = 50;
const EMPTY_AUDIT_FILTERS: AuditFilters = {
  actor_user_id: '', action: '', resource_type: '', occurred_after: '', occurred_before: '',
};

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1').replace(/\/$/, '');

function auditQuery(filters: AuditFilters, cursor?: AuditEvent): string {
  const params = new URLSearchParams({ limit: String(AUDIT_PAGE_SIZE) });
  for (const key of ['actor_user_id', 'action', 'resource_type'] as const) {
    const value = filters[key].trim();
    if (value) params.set(key, value);
  }
  if (filters.occurred_after) params.set('occurred_after', new Date(filters.occurred_after).toISOString());
  if (filters.occurred_before) params.set('occurred_before', new Date(filters.occurred_before).toISOString());
  if (cursor) {
    params.set('before_occurred_at', cursor.occurred_at);
    params.set('before_event_id', cursor.id);
  }
  return params.toString();
}

async function api<T>(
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
    const detail = payload && typeof payload.detail === 'string' ? payload.detail : 'The request could not be completed.';
    throw new Error(detail);
  }
  return payload as T;
}

function Login({ onLogin }: { onLogin: (session: Session) => void }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const result = await api<{ access_token: string; user: AdminUser }>('/login', {
        method: 'POST',
        body: { email, password },
      });
      if (result.user.role !== 'admin') {
        throw new Error('This account does not have administrator access.');
      }
      onLogin({ accessToken: result.access_token, user: result.user });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to sign in.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login-layout">
      <section className="login-card" aria-labelledby="login-title">
        <div className="brand-mark" aria-hidden="true">M</div>
        <p className="eyebrow">MEDCONNECT X · ADMIN</p>
        <h1 id="login-title">Review doctor credentials</h1>
        <p className="muted">Sign in with an administrator account to manage verification requests.</p>
        <form onSubmit={submit} className="form-stack">
          <label>
            Email address
            <input autoComplete="username" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
          </label>
          <label>
            Password
            <input autoComplete="current-password" type="password" value={password} onChange={(event) => setPassword(event.target.value)} required />
          </label>
          {error && <p className="notice notice-error" role="alert">{error}</p>}
          <button className="button button-primary button-wide" type="submit" disabled={busy}>
            {busy ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
      </section>
    </main>
  );
}

function AdminDashboard({ session, onLogout }: { session: Session; onLogout: () => void }) {
  const [page, setPage] = useState<DashboardPage>('verification');
  const [filter, setFilter] = useState<QueueFilter>('pending');
  const [requests, setRequests] = useState<Verification[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [reloadKey, setReloadKey] = useState(0);
  const [auditReloadKey, setAuditReloadKey] = useState(0);

  useEffect(() => {
    if (page !== 'verification') return;
    let active = true;
    setLoading(true);
    setError('');
    api<Verification[]>(`/admin/doctor-verifications?status=${filter}`, { token: session.accessToken })
      .then((items) => { if (active) setRequests(items); })
      .catch((reason: unknown) => { if (active) setError(reason instanceof Error ? reason.message : 'Unable to load requests.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [filter, page, reloadKey, session.accessToken]);

  async function review(request: Verification, decision: 'approved' | 'rejected') {
    setBusyId(request.id);
    setError('');
    setNotice('');
    try {
      await api<Verification>(`/admin/doctor-verifications/${request.id}`, {
        method: 'PATCH',
        token: session.accessToken,
        body: { decision, note: notes[request.id]?.trim() || null },
      });
      setNotice(`${request.doctor_name}'s request was ${decision}.`);
      setReloadKey((value) => value + 1);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to update this request.');
    } finally {
      setBusyId('');
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="wordmark" href="#home" aria-label="MEDCONNECT X Admin home"><span className="brand-mark brand-mark-small">M</span><span>MEDCONNECT <b>X</b></span></a>
        <div className="account-menu"><span className="account-name">{session.user.full_name || session.user.email}</span><button className="button button-quiet" onClick={onLogout}>Sign out</button></div>
      </header>
      <main className="dashboard">
        <nav className="dashboard-tabs" role="tablist" aria-label="Administrator sections">
          <button role="tab" aria-selected={page === 'verification'} className={`section-tab ${page === 'verification' ? 'section-tab-active' : ''}`} onClick={() => setPage('verification')}>Doctor verification</button>
          <button role="tab" aria-selected={page === 'audit'} className={`section-tab ${page === 'audit' ? 'section-tab-active' : ''}`} onClick={() => setPage('audit')}>Audit activity</button>
        </nav>
        <section className="page-heading">
          <div>
            <p className="eyebrow">{page === 'verification' ? 'PRACTICE NETWORK' : 'SECURITY & OPERATIONS'}</p>
            <h1>{page === 'verification' ? 'Doctor verification' : 'Audit activity'}</h1>
            <p className="muted">{page === 'verification' ? 'Review license information before a doctor appears in patient discovery.' : 'Review who performed sensitive actions and which records were affected.'}</p>
          </div>
          <button className="button button-secondary" onClick={() => page === 'verification' ? setReloadKey((value) => value + 1) : setAuditReloadKey((value) => value + 1)} disabled={page === 'verification' && loading}>Refresh {page === 'verification' ? 'queue' : 'activity'}</button>
        </section>

        {page === 'audit' ? <AuditLogPanel token={session.accessToken} reloadKey={auditReloadKey} /> : <section className="queue-panel" aria-label="Doctor verification requests">
          <div className="queue-toolbar">
            <div className="filter-tabs" role="tablist" aria-label="Request status">
              {(['pending', 'approved', 'rejected'] as QueueFilter[]).map((value) => (
                <button key={value} role="tab" aria-selected={filter === value} className={`filter-tab ${filter === value ? 'filter-tab-active' : ''}`} onClick={() => setFilter(value)}>
                  {value[0].toUpperCase() + value.slice(1)}
                </button>
              ))}
            </div>
            <span className="count-label">{loading ? 'Loading…' : `${requests.length} ${requests.length === 1 ? 'request' : 'requests'}`}</span>
          </div>

          {error && <p className="notice notice-error" role="alert">{error}</p>}
          {notice && <p className="notice notice-success" role="status">{notice}</p>}
          {loading ? <div className="empty-state"><span className="spinner" />Loading verification requests</div> : requests.length === 0 ? (
            <div className="empty-state"><span className="empty-icon">✓</span><h2>All clear</h2><p>There are no {filter} verification requests.</p></div>
          ) : (
            <div className="request-list">
              {requests.map((request) => (
                <article className="request-card" key={request.id}>
                  <div className="request-heading">
                    <div className="avatar" aria-hidden="true">{request.doctor_name.slice(0, 1).toUpperCase()}</div>
                    <div className="request-person"><h2>{request.doctor_name}</h2><a href={`mailto:${request.doctor_email}`}>{request.doctor_email}</a></div>
                    <span className={`status-pill status-${request.status}`}>{request.status}</span>
                  </div>
                  <dl className="credential-grid">
                    <div><dt>Specialty</dt><dd>{request.specialty}</dd></div>
                    <div><dt>License number</dt><dd>{request.license_number}</dd></div>
                    <div><dt>Issuing region</dt><dd>{request.issuing_region}</dd></div>
                    <div><dt>Submitted</dt><dd>{new Date(request.submitted_at).toLocaleDateString()}</dd></div>
                  </dl>
                  {request.status === 'pending' ? (
                    <div className="review-actions">
                      <label className="note-field">Review note <span className="muted">(optional)</span>
                        <input value={notes[request.id] ?? ''} onChange={(event) => setNotes((current) => ({ ...current, [request.id]: event.target.value }))} placeholder="Add context for the doctor" />
                      </label>
                      <div className="button-row">
                        <button className="button button-danger" onClick={() => review(request, 'rejected')} disabled={busyId === request.id}>{busyId === request.id ? 'Saving…' : 'Reject'}</button>
                        <button className="button button-primary" onClick={() => review(request, 'approved')} disabled={busyId === request.id}>{busyId === request.id ? 'Saving…' : 'Approve doctor'}</button>
                      </div>
                    </div>
                  ) : request.reviewer_note ? <p className="review-note"><b>Review note:</b> {request.reviewer_note}</p> : null}
                </article>
              ))}
            </div>
          )}
        </section>
        }
        {page === 'verification' && <p className="privacy-note">Credential details are restricted to the doctor and authorized administrators. Verify credentials against the relevant licensing authority before approval.</p>}
      </main>
    </div>
  );
}

function AuditLogPanel({ token, reloadKey }: { token: string; reloadKey: number }) {
  const [draftFilters, setDraftFilters] = useState<AuditFilters>(EMPTY_AUDIT_FILTERS);
  const [appliedFilters, setAppliedFilters] = useState<AuditFilters>(EMPTY_AUDIT_FILTERS);
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    setEvents([]);
    setHasMore(false);
    api<AuditEvent[]>(`/admin/audit-events?${auditQuery(appliedFilters)}`, { token })
      .then((items) => {
        if (!active) return;
        setEvents(items);
        setHasMore(items.length === AUDIT_PAGE_SIZE);
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : 'Unable to load audit activity.');
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [appliedFilters, reloadKey, token]);

  async function loadOlder() {
    const lastEvent = events.at(-1);
    if (!lastEvent || loadingMore) return;
    setLoadingMore(true);
    setError('');
    try {
      const older = await api<AuditEvent[]>(`/admin/audit-events?${auditQuery(appliedFilters, lastEvent)}`, { token });
      setEvents((current) => [...current, ...older]);
      setHasMore(older.length === AUDIT_PAGE_SIZE);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load older audit activity.');
    } finally {
      setLoadingMore(false);
    }
  }

  function updateFilter<K extends keyof AuditFilters>(key: K, value: AuditFilters[K]) {
    setDraftFilters((current) => ({ ...current, [key]: value }));
  }

  return (
    <section className="queue-panel audit-panel" aria-label="Audit activity">
      <form className="audit-filters" onSubmit={(event) => { event.preventDefault(); setAppliedFilters({ ...draftFilters }); }}>
        <label>Actor ID<input value={draftFilters.actor_user_id} onChange={(event) => updateFilter('actor_user_id', event.target.value)} maxLength={64} /></label>
        <label>Action<input value={draftFilters.action} onChange={(event) => updateFilter('action', event.target.value)} maxLength={80} placeholder="e.g. medical_record.created" /></label>
        <label>Resource type<input value={draftFilters.resource_type} onChange={(event) => updateFilter('resource_type', event.target.value)} maxLength={80} placeholder="e.g. appointment" /></label>
        <label>From<input type="datetime-local" value={draftFilters.occurred_after} onChange={(event) => updateFilter('occurred_after', event.target.value)} /></label>
        <label>To<input type="datetime-local" value={draftFilters.occurred_before} onChange={(event) => updateFilter('occurred_before', event.target.value)} /></label>
        <div className="audit-filter-actions">
          <button className="button button-primary" type="submit">Apply filters</button>
          <button className="button button-quiet" type="button" onClick={() => { setDraftFilters(EMPTY_AUDIT_FILTERS); setAppliedFilters({ ...EMPTY_AUDIT_FILTERS }); }}>Clear</button>
        </div>
      </form>
      <p className="audit-privacy-note">This view contains action and resource metadata only. Clinical content, credentials, and request payloads are not included.</p>
      {error && <p className="notice notice-error" role="alert">{error}</p>}
      {loading ? <div className="empty-state"><span className="spinner" />Loading audit activity</div> : events.length === 0 ? (
        <div className="empty-state"><span className="empty-icon">✓</span><h2>No matching activity</h2><p>Try a wider time range or clear the filters.</p></div>
      ) : (
        <div className="audit-table-scroll">
          <table className="audit-table">
            <thead><tr><th scope="col">Occurred</th><th scope="col">Actor ID</th><th scope="col">Action</th><th scope="col">Resource</th><th scope="col">Resource ID</th></tr></thead>
            <tbody>{events.map((event) => (
              <tr key={event.id}>
                <td>{new Date(event.occurred_at).toLocaleString()}</td>
                <td><code>{event.actor_user_id ?? '—'}</code></td>
                <td><span className="audit-action">{event.action}</span></td>
                <td>{event.resource_type}</td>
                <td><code>{event.resource_id ?? '—'}</code></td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {!loading && events.length > 0 && hasMore && <div className="load-older"><button className="button button-secondary" onClick={loadOlder} disabled={loadingMore}>{loadingMore ? 'Loading…' : 'Load older activity'}</button></div>}
    </section>
  );
}

function App() {
  const [session, setSession] = useState<Session | null>(null);
  return session
    ? <AdminDashboard session={session} onLogout={() => setSession(null)} />
    : <Login onLogin={setSession} />;
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
