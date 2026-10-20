import { StrictMode, useEffect, useState, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import { AuditLogPanel } from './features/audit/AuditLogPanel';
import { api } from './services/api';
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

  async function signOut() {
    try {
      await api<null>('/logout', { token: session.accessToken });
    } catch (_) {
      // Clear the local admin session even if the token has expired or the API is unavailable.
    } finally {
      onLogout();
    }
  }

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
        <div className="account-menu"><span className="account-name">{session.user.full_name || session.user.email}</span><button className="button button-quiet" onClick={() => { void signOut(); }}>Sign out</button></div>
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
