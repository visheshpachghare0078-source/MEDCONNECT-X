import { StrictMode, useEffect, useState, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import { AuditLogPanel } from './features/audit/AuditLogPanel';
import { OperationsPanel } from './features/operations/OperationsPanel';
import { AIAnalyticsPanel } from './features/analytics/AIAnalyticsPanel';
import { CoordinationRequestsPanel } from './features/coordination/CoordinationRequestsPanel';
import { TechniciansPanel } from './features/technicians/TechniciansPanel';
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
  has_verification_document: boolean;
  status: 'pending' | 'approved' | 'rejected';
  submitted_at: string;
  reviewed_at: string | null;
  reviewer_note: string | null;
};
const PRIVACY_REQUEST_TYPE_DESCRIPTIONS: Record<PrivacyRequest['request_type'], string> = {
  access: 'Request a portable copy of the personal data stored in the user account, including profile, medical records, prescriptions, and visits.',
  correction: 'Ask an administrator to review and update inaccurate or incomplete personal information linked to the user account.',
  deletion: 'Ask an administrator to permanently anonymise the user’s personal data and sign them out of all devices. This cannot be undone.',
};

type QueueFilter = 'pending' | 'approved' | 'rejected';
type DashboardPage = 'verification' | 'technicians' | 'audit' | 'privacy' | 'coordination' | 'operations' | 'ai_analytics';
type PrivacyRequest = {
  id: string;
  user_id: string;
  user_email: string;
  user_display_name: string | null;
  request_type: 'access' | 'correction' | 'deletion';
  status: 'received' | 'in_review' | 'completed' | 'declined';
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  reviewer_user_id: string | null;
  description?: string | null;
};

function Login({ onLogin }: { onLogin: (session: Session) => void }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [mfaCode, setMfaCode] = useState('');
  const [resetCode, setResetCode] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [resetMode, setResetMode] = useState(false);
  const [resetRequested, setResetRequested] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const result = await api<{ access_token: string; user: AdminUser }>('/login', {
        method: 'POST',
        body: { email, password, mfa_code: mfaCode },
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

  async function requestReset(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const response = await api<{ message: string }>('/password-reset/request', {
        method: 'POST',
        body: { email },
      });
      setNotice(response.message);
      setResetRequested(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to request a reset code.');
    } finally {
      setBusy(false);
    }
  }

  async function confirmReset(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await api<null>('/password-reset/confirm', {
        method: 'POST',
        body: { token: resetCode.trim(), new_password: newPassword },
      });
      setResetMode(false);
      setResetRequested(false);
      setPassword('');
      setResetCode('');
      setNewPassword('');
      setNotice('Password updated. Sign in with your new password.');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to reset the password.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login-layout">
      <section className="login-card" aria-labelledby="login-title">
        <div className="brand-mark" aria-hidden="true">M</div>
        <p className="eyebrow">MEDCONNECT X · ADMIN</p>
        <h1 id="login-title">{resetMode ? 'Reset your password' : 'Review doctor credentials'}</h1>
        <p className="muted">{resetMode ? 'Request a one-time code, then enter it with a new password.' : 'Sign in with your administrator password and current authenticator code.'}</p>
        {resetMode ? (
          <form onSubmit={resetRequested ? confirmReset : requestReset} className="form-stack">
            <label>Email address<input autoComplete="email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
            {resetRequested && <>
              <label>One-time code<input autoComplete="one-time-code" value={resetCode} onChange={(event) => setResetCode(event.target.value)} minLength={32} maxLength={128} required /></label>
              <label>New password<input autoComplete="new-password" type="password" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} minLength={12} maxLength={128} required /></label>
            </>}
            {notice && <p className="notice notice-success" role="status">{notice}</p>}
            {error && <p className="notice notice-error" role="alert">{error}</p>}
            <button className="button button-primary button-wide" type="submit" disabled={busy}>
              {busy ? 'Please wait…' : resetRequested ? 'Update password' : 'Send reset code'}
            </button>
            <button className="button button-quiet" type="button" onClick={() => { setResetMode(false); setResetRequested(false); setError(''); setNotice(''); }}>Back to sign in</button>
          </form>
        ) : (
          <form onSubmit={submit} className="form-stack">
            <label>
              Email address
              <input autoComplete="username" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
            </label>
            <label>
              Password
              <input autoComplete="current-password" type="password" value={password} onChange={(event) => setPassword(event.target.value)} required />
            </label>
            <label>
              Authenticator code
              <input
                autoComplete="one-time-code"
                inputMode="numeric"
                type="text"
                value={mfaCode}
                onChange={(event) => setMfaCode(event.target.value.replace(/\D/g, '').slice(0, 6))}
                pattern="[0-9]{6}"
                minLength={6}
                maxLength={6}
                aria-describedby="mfa-code-help"
                required
              />
            </label>
            <p className="muted" id="mfa-code-help">Enter the current six-digit code from your authenticator app.</p>
            {notice && <p className="notice notice-success" role="status">{notice}</p>}
            {error && <p className="notice notice-error" role="alert">{error}</p>}
            <button className="button button-primary button-wide" type="submit" disabled={busy}>
              {busy ? 'Signing in…' : 'Sign in'}
            </button>
            <button className="button button-quiet" type="button" onClick={() => { setResetMode(true); setError(''); setNotice(''); }}>Forgot password?</button>
          </form>
        )}
      </section>
    </main>
  );
}

function AdminDashboard({ session, onLogout }: { session: Session; onLogout: () => void }) {
  const [page, setPage] = useState<DashboardPage>('verification');
  const [filter, setFilter] = useState<QueueFilter>('pending');
  const [requests, setRequests] = useState<Verification[]>([]);
  const [hasMoreRequests, setHasMoreRequests] = useState(false);
  const [loadingMoreRequests, setLoadingMoreRequests] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState('');
  const [documentBusyId, setDocumentBusyId] = useState('');
  const [documentLinks, setDocumentLinks] = useState<Record<string, { url: string; expiresAt: string }>>({});
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [reloadKey, setReloadKey] = useState(0);
  const [auditReloadKey, setAuditReloadKey] = useState(0);
  const [privacyRequests, setPrivacyRequests] = useState<PrivacyRequest[]>([]);
  const [hasMorePrivacyRequests, setHasMorePrivacyRequests] = useState(false);
  const [loadingMorePrivacyRequests, setLoadingMorePrivacyRequests] = useState(false);
  const [privacyLoading, setPrivacyLoading] = useState(false);
  const [privacyBusyId, setPrivacyBusyId] = useState('');
  const [privacyError, setPrivacyError] = useState('');
  const [privacyNotice, setPrivacyNotice] = useState('');
  const [privacyReloadKey, setPrivacyReloadKey] = useState(0);
  const [operationsReloadKey, setOperationsReloadKey] = useState(0);

  async function signOut() {
    try {
      await api<null>('/logout', { token: session.accessToken });
    } catch {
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
    api<Verification[]>(`/admin/doctor-verifications?status=${filter}&limit=50`, { token: session.accessToken })
      .then((items) => { if (active) { setRequests(items); setHasMoreRequests(items.length === 50); } })
      .catch((reason: unknown) => { if (active) setError(reason instanceof Error ? reason.message : 'Unable to load requests.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [filter, page, reloadKey, session.accessToken]);

  useEffect(() => {
    if (page !== 'privacy') return;
    let active = true;
    setPrivacyLoading(true);
    setPrivacyError('');
    api<PrivacyRequest[]>('/admin/privacy-requests?limit=100', { token: session.accessToken })
      .then((items) => { if (active) { setPrivacyRequests(items); setHasMorePrivacyRequests(items.length === 100); } })
      .catch((reason: unknown) => { if (active) setPrivacyError(reason instanceof Error ? reason.message : 'Unable to load privacy requests.'); })
      .finally(() => { if (active) setPrivacyLoading(false); });
    return () => { active = false; };
  }, [page, privacyReloadKey, session.accessToken]);

  async function updatePrivacyRequest(request: PrivacyRequest, nextStatus: 'in_review' | 'completed' | 'declined') {
    setPrivacyBusyId(request.id);
    setPrivacyError('');
    setPrivacyNotice('');
    try {
      await api<PrivacyRequest>(`/admin/privacy-requests/${request.id}`, {
        method: 'PATCH',
        token: session.accessToken,
        body: { status: nextStatus },
      });
      setPrivacyNotice(`Request ${request.id.slice(0, 8)} was marked ${nextStatus.replace('_', ' ')}.`);
      setPrivacyReloadKey((value) => value + 1);
    } catch (reason) {
      setPrivacyError(reason instanceof Error ? reason.message : 'Unable to update this request.');
    } finally {
      setPrivacyBusyId('');
    }
  }

  async function loadMoreRequests() {
    if (loadingMoreRequests || !hasMoreRequests || requests.length === 0) return;
    const last = requests[requests.length - 1];
    setLoadingMoreRequests(true);
    setError('');
    try {
      const query = new URLSearchParams({
        status: filter,
        limit: '50',
        after_submitted_at: last.submitted_at,
        after_request_id: last.id,
      });
      const items = await api<Verification[]>(`/admin/doctor-verifications?${query}`, { token: session.accessToken });
      setRequests((current) => [...current, ...items]);
      setHasMoreRequests(items.length === 50);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load more requests.');
    } finally {
      setLoadingMoreRequests(false);
    }
  }

  async function loadMorePrivacyRequests() {
    if (loadingMorePrivacyRequests || !hasMorePrivacyRequests || privacyRequests.length === 0) return;
    const last = privacyRequests[privacyRequests.length - 1];
    setLoadingMorePrivacyRequests(true);
    setPrivacyError('');
    try {
      const query = new URLSearchParams({
        limit: '100',
        after_created_at: last.created_at,
        after_request_id: last.id,
      });
      const items = await api<PrivacyRequest[]>(`/admin/privacy-requests?${query}`, { token: session.accessToken });
      setPrivacyRequests((current) => [...current, ...items]);
      setHasMorePrivacyRequests(items.length === 100);
    } catch (reason) {
      setPrivacyError(reason instanceof Error ? reason.message : 'Unable to load more privacy requests.');
    } finally {
      setLoadingMorePrivacyRequests(false);
    }
  }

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

  async function getVerificationDocumentLink(request: Verification) {
    setDocumentBusyId(request.id);
    setError('');
    setNotice('');
    try {
      const link = await api<{ url: string; expires_at: string }>(
        `/admin/doctor-verifications/${encodeURIComponent(request.id)}/document-link`,
        { method: 'POST', token: session.accessToken },
      );
      setDocumentLinks((current) => ({
        ...current,
        [request.id]: { url: link.url, expiresAt: link.expires_at },
      }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to open this verification document.');
    } finally {
      setDocumentBusyId('');
    }
  }

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <header className="topbar">
        <a className="wordmark" href="#home" aria-label="MEDCONNECT X Admin home"><span className="brand-mark brand-mark-small">M</span><span>MEDCONNECT <b>X</b></span></a>
        <div className="account-menu"><span className="account-name">{session.user.full_name || session.user.email}</span><button className="button button-quiet" onClick={() => { void signOut(); }}>Sign out</button></div>
      </header>
      <main className="dashboard" id="main-content">
        <nav className="dashboard-tabs" aria-label="Administrator sections">
          <button type="button" aria-current={page === 'verification' ? 'page' : undefined} className={`section-tab ${page === 'verification' ? 'section-tab-active' : ''}`} onClick={() => setPage('verification')}>Doctor verification</button>
          <button type="button" aria-current={page === 'technicians' ? 'page' : undefined} className={`section-tab ${page === 'technicians' ? 'section-tab-active' : ''}`} onClick={() => setPage('technicians')}>Manage Radiology Technicians</button>
          <button type="button" aria-current={page === 'audit' ? 'page' : undefined} className={`section-tab ${page === 'audit' ? 'section-tab-active' : ''}`} onClick={() => setPage('audit')}>Audit log</button>
          <button type="button" aria-current={page === 'privacy' ? 'page' : undefined} className={`section-tab ${page === 'privacy' ? 'section-tab-active' : ''}`} onClick={() => setPage('privacy')}>Privacy requests</button>
          <button type="button" aria-current={page === 'coordination' ? 'page' : undefined} className={`section-tab ${page === 'coordination' ? 'section-tab-active' : ''}`} onClick={() => setPage('coordination')}>Care coordination</button>
          <button type="button" aria-current={page === 'operations' ? 'page' : undefined} className={`section-tab ${page === 'operations' ? 'section-tab-active' : ''}`} onClick={() => setPage('operations')}>Operations</button>
          <button type="button" aria-current={page === 'ai_analytics' ? 'page' : undefined} className={`section-tab ${page === 'ai_analytics' ? 'section-tab-active' : ''}`} onClick={() => setPage('ai_analytics')}>AI & Safety</button>
        </nav>
        <section className="page-heading">
          <div>
            <p className="eyebrow">{page === 'verification' || page === 'technicians' ? 'PRACTICE NETWORK' : page === 'audit' || page === 'operations' ? 'SECURITY & OPERATIONS' : 'USER SUPPORT'}</p>
            <h1>{page === 'verification' ? 'Doctor verification' : page === 'technicians' ? 'Manage Radiology Technicians' : page === 'audit' ? 'Audit log' : page === 'operations' ? 'Operations' : page === 'coordination' ? 'Care coordination' : 'Privacy requests'}</h1>
            <p className="muted">{page === 'verification' ? 'Review license information before a doctor appears in patient discovery.' : page === 'technicians' ? 'Register, verify credentials, and manage activation status for radiology technicians.' : page === 'audit' ? 'Review administrative actions and associated resource metadata.' : page === 'operations' ? 'Monitor service health and aggregate operational queues.' : page === 'coordination' ? 'Review patient-confirmed request categories and update their handling status.' : 'Review access, correction, and deletion requests using the approved fulfillment procedure.'}</p>
          </div>
          {page !== 'privacy' && page !== 'coordination' && page !== 'technicians' && <button className="button button-secondary" onClick={() => page === 'verification' ? setReloadKey((value) => value + 1) : page === 'audit' ? setAuditReloadKey((value) => value + 1) : setOperationsReloadKey((value) => value + 1)}>Refresh {page === 'verification' ? 'queue' : page === 'audit' ? 'log' : 'summary'}</button>}
        </section>

        {page === 'technicians' ? <TechniciansPanel token={session.accessToken} /> : page === 'coordination' ? <CoordinationRequestsPanel token={session.accessToken} /> : page === 'ai_analytics' ? <AIAnalyticsPanel token={session.accessToken} /> : page === 'operations' ? <OperationsPanel token={session.accessToken} reloadKey={operationsReloadKey} onNavigateTab={setPage} /> : page === 'audit' ? <AuditLogPanel token={session.accessToken} reloadKey={auditReloadKey} /> : page === 'privacy' ? (
          <section className="queue-panel" aria-label="User privacy requests" aria-busy={privacyLoading}>
            <div className="queue-toolbar">
              <h2>Data access and account requests</h2>
              <button className="button button-secondary" onClick={() => setPrivacyReloadKey((value) => value + 1)} disabled={privacyLoading}>Refresh queue</button>
            </div>
            {privacyError && <p className="notice notice-error" role="alert">{privacyError}</p>}
            {privacyNotice && <p className="notice notice-success" role="status">{privacyNotice}</p>}
            {privacyLoading ? <div className="empty-state" role="status" aria-live="polite">Loading privacy requests</div> : privacyRequests.length === 0 ? (
              <div className="empty-state" role="status" aria-live="polite"><h2>No privacy requests</h2><p>No open requests have been submitted.</p></div>
            ) : (
              <div className="request-list">
                {privacyRequests.map((request) => (
                  <article className="request-card" key={request.id}>
                    <div className="request-heading">
                      <div className="request-person">
                        <h2>{request.request_type[0].toUpperCase() + request.request_type.slice(1)} request</h2>
                        <p className="muted">{request.user_display_name || request.user_email} · <code>{request.user_id}</code></p>
                      </div>
                      <span className={`status-pill status-${request.status}`}>{request.status.replace('_', ' ')}</span>
                    </div>
                    <p className="muted">{PRIVACY_REQUEST_TYPE_DESCRIPTIONS[request.request_type]}</p>
                    {request.description && (
                      <p className="privacy-request-message"><strong>User message:</strong> {request.description}</p>
                    )}
                    <p className="muted">Submitted {new Date(request.created_at).toLocaleString()}</p>
                    {request.status === 'received' ? (
                      <button className="button button-primary" onClick={() => updatePrivacyRequest(request, 'in_review')} disabled={privacyBusyId === request.id}>
                        {privacyBusyId === request.id ? 'Saving…' : 'Start review'}
                      </button>
                    ) : request.status === 'in_review' ? (
                      <div className="button-row">
                        <button className="button button-danger" onClick={() => updatePrivacyRequest(request, 'declined')} disabled={privacyBusyId === request.id}>Decline</button>
                        <button className="button button-primary" onClick={() => updatePrivacyRequest(request, 'completed')} disabled={privacyBusyId === request.id}>Mark handled</button>
                      </div>
                    ) : null}
                  </article>
                ))}
              </div>
            )}
            {hasMorePrivacyRequests && (
              <button
                className="button button-secondary"
                onClick={() => { void loadMorePrivacyRequests(); }}
                disabled={loadingMorePrivacyRequests}
              >
                {loadingMorePrivacyRequests ? 'Loading…' : 'Load more requests'}
              </button>
            )}
            <p className="privacy-note">This queue tracks requests only. Use the approved fulfillment procedure; these controls do not export, alter, or delete user data.</p>
          </section>
        ) : <section className="queue-panel" aria-label="Doctor verification requests">
          <div className="queue-toolbar">
            <div className="filter-tabs" aria-label="Request status filter">
              {(['pending', 'approved', 'rejected'] as QueueFilter[]).map((value) => (
                <button key={value} type="button" aria-pressed={filter === value} className={`filter-tab ${filter === value ? 'filter-tab-active' : ''}`} onClick={() => setFilter(value)}>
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
                  <div className="verification-document">
                    {request.has_verification_document ? (
                      <>
                        <button
                          className="button button-secondary"
                          type="button"
                          onClick={() => { void getVerificationDocumentLink(request); }}
                          disabled={documentBusyId === request.id}
                        >
                          {documentBusyId === request.id ? 'Preparing secure link…' : 'Get secure document link'}
                        </button>
                        {documentLinks[request.id] && (
                          <p className="muted" role="status">
                            <a href={documentLinks[request.id].url} target="_blank" rel="noreferrer noopener">
                              Download license document
                            </a>
                            {' · Link expires '}
                            {new Date(documentLinks[request.id].expiresAt).toLocaleTimeString()}
                          </p>
                        )}
                      </>
                    ) : (
                      <p className="notice notice-error" role="status">
                        No license document is stored with this request. Attach proof before approving a pending request.
                      </p>
                    )}
                  </div>
                  {request.status === 'pending' ? (
                    <div className="review-actions">
                      <label className="note-field">Review note <span className="muted">(optional)</span>
                        <input value={notes[request.id] ?? ''} onChange={(event) => setNotes((current) => ({ ...current, [request.id]: event.target.value }))} placeholder="Add context for the doctor" />
                      </label>
                      <div className="button-row">
                        <button className="button button-danger" onClick={() => review(request, 'rejected')} disabled={busyId === request.id}>{busyId === request.id ? 'Saving…' : 'Reject'}</button>
                        <button className="button button-primary" onClick={() => review(request, 'approved')} disabled={busyId === request.id || !request.has_verification_document}>{busyId === request.id ? 'Saving…' : 'Approve doctor'}</button>
                      </div>
                    </div>
                  ) : request.reviewer_note ? <p className="review-note"><b>Review note:</b> {request.reviewer_note}</p> : null}
                </article>
              ))}
            </div>
          )}
          {!loading && hasMoreRequests && (
            <div className="queue-pagination">
              <button className="button button-secondary" onClick={loadMoreRequests} disabled={loadingMoreRequests}>
                {loadingMoreRequests ? 'Loading…' : 'Load older requests'}
              </button>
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

const rootElement = document.getElementById('root');
if (rootElement) {
  createRoot(rootElement).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}
