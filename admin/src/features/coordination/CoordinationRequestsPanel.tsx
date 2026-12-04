import { useEffect, useState } from 'react';
import { api } from '../../services/api';

type RequestStatus = 'received' | 'in_review' | 'completed' | 'declined';
type CoordinationRequest = {
  id: string;
  user_id: string;
  category: string;
  suggested_category: string | null;
  model_version: string | null;
  status: RequestStatus;
  created_at: string;
};

const labels: Record<string, string> = {
  appointment_change: 'Appointment help',
  records_documents: 'Records or document help',
  account_connection: 'Account or doctor connection',
  prescription_records: 'Existing prescription record',
};

export function CoordinationRequestsPanel({ token }: { token: string }) {
  const [requests, setRequests] = useState<CoordinationRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const feedbackRequests = requests.filter((request) => request.model_version !== null);
  const changedSuggestionCount = feedbackRequests.filter((request) => request.suggested_category !== null && request.suggested_category !== request.category).length;
  const suggestionCount = feedbackRequests.filter((request) => request.suggested_category !== null).length;
  const abstentionCount = feedbackRequests.length - suggestionCount;

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    api<CoordinationRequest[]>('/admin/coordination-requests?limit=100', { token })
      .then((items) => { if (active) setRequests(items); })
      .catch((reason: unknown) => { if (active) setError(reason instanceof Error ? reason.message : 'Unable to load requests.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [reloadKey, token]);

  async function update(request: CoordinationRequest, next: 'in_review' | 'completed' | 'declined') {
    setBusyId(request.id);
    setError('');
    setNotice('');
    try {
      await api(`/admin/coordination-requests/${request.id}`, { method: 'PATCH', token, body: { status: next } });
      setNotice(`Request ${request.id.slice(0, 8)} marked ${next.replace('_', ' ')}.`);
      setReloadKey((value) => value + 1);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to update this request.');
    } finally {
      setBusyId('');
    }
  }

  return <section className="queue-panel" aria-label="Care coordination requests" aria-busy={loading}>
    <div className="queue-toolbar">
      <h2>Category-only support queue</h2>
      <button className="button button-secondary" onClick={() => setReloadKey((value) => value + 1)} disabled={loading}>Refresh queue</button>
    </div>
    <p className="privacy-note">Among {feedbackRequests.length} feedback-enabled requests on this page, {changedSuggestionCount} patient-selected categories differed from a model suggestion and {abstentionCount} had no suggestion. These are correction signals, not verified ground truth. The typed description is not stored.</p>
    {error && <p className="notice notice-error" role="alert">{error}</p>}
    {notice && <p className="notice notice-success" role="status">{notice}</p>}
    {loading ? <div className="empty-state" role="status">Loading coordination requests</div> : requests.length === 0 ? (
      <div className="empty-state"><h2>No coordination requests</h2><p>Confirmed category requests will appear here.</p></div>
    ) : <div className="request-list">{requests.map((request) => <article className="request-card" key={request.id}>
      <div className="request-heading"><div className="request-person"><h2>{labels[request.category] ?? 'Other support'}</h2><p className="muted">Patient ID: <code>{request.user_id}</code></p></div><span className={`status-pill status-${request.status}`}>{request.status.replace('_', ' ')}</span></div>
      {request.suggested_category && <p className="muted">AI suggested: {labels[request.suggested_category] ?? request.suggested_category}{request.suggested_category !== request.category ? ' · Patient chose a different category' : ' · Patient kept the suggestion'} · {request.model_version ?? 'model version unavailable'}</p>}
      <p className="muted">Submitted {new Date(request.created_at).toLocaleString()}</p>
      {request.status === 'received' ? <button className="button button-primary" onClick={() => update(request, 'in_review')} disabled={busyId === request.id}>{busyId === request.id ? 'Saving…' : 'Start review'}</button> : request.status === 'in_review' ? <div className="button-row">
        <button className="button button-danger" onClick={() => update(request, 'declined')} disabled={busyId === request.id}>Close request</button>
        <button className="button button-primary" onClick={() => update(request, 'completed')} disabled={busyId === request.id}>Mark handled</button>
      </div> : null}
    </article>)}</div>}
  </section>;
}
