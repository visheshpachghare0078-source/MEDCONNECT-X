import { useEffect, useState, type FormEvent } from 'react';
import { api, getApiBaseUrl } from '../../services/api';

type TechnicianProfile = {
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  mobile_number: string;
  qualification: string;
  diagnostic_centre: string;
  certification_document_key: string | null;
  verification_status: 'pending' | 'approved' | 'rejected';
  reviewer_note: string | null;
  verified_at: string | null;
  created_at: string;
};

export function TechniciansPanel({ token }: { token: string }) {
  const [technicians, setTechnicians] = useState<TechnicianProfile[]>([]);
  const [filter, setFilter] = useState<'all' | 'pending' | 'approved' | 'rejected'>('all');
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [certUrls, setCertUrls] = useState<Record<string, string>>({});

  // Registration form
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [mobileNumber, setMobileNumber] = useState('');
  const [qualification, setQualification] = useState('');
  const [diagnosticCentre, setDiagnosticCentre] = useState('');
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    const qs = filter === 'all' ? '' : `?verification_status=${filter}`;
    api<TechnicianProfile[]>(`/admin/radiology-technicians${qs}`, { token })
      .then((items) => {
        if (active) setTechnicians(items);
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : 'Unable to load technicians.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [filter, reloadKey, token]);

  async function createTechnician(event: FormEvent) {
    event.preventDefault();
    setCreating(true);
    setError('');
    setNotice('');
    try {
      await api<TechnicianProfile>('/admin/radiology-technicians', {
        method: 'POST',
        token,
        body: {
          full_name: fullName.trim(),
          email: email.trim(),
          password,
          mobile_number: mobileNumber.trim(),
          qualification: qualification.trim(),
          diagnostic_centre: diagnosticCentre.trim(),
        },
      });
      setFullName('');
      setEmail('');
      setPassword('');
      setMobileNumber('');
      setQualification('');
      setDiagnosticCentre('');
      setNotice('Radiology technician account registered. Review and verify credentials below.');
      setReloadKey((v) => v + 1);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to create technician.');
    } finally {
      setCreating(false);
    }
  }

  async function verifyTechnician(userId: string, status: 'approved' | 'rejected') {
    setBusyId(userId);
    setError('');
    setNotice('');
    try {
      await api<TechnicianProfile>(`/admin/radiology-technicians/${encodeURIComponent(userId)}/verify`, {
        method: 'POST',
        token,
        body: { status, reviewer_note: notes[userId]?.trim() || null },
      });
      setNotice(`Technician verification marked ${status}.`);
      setReloadKey((v) => v + 1);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to update verification.');
    } finally {
      setBusyId('');
    }
  }

  async function toggleActivation(tech: TechnicianProfile) {
    setBusyId(tech.user_id);
    setError('');
    setNotice('');
    try {
      await api<TechnicianProfile>(`/admin/radiology-technicians/${encodeURIComponent(tech.user_id)}/status`, {
        method: 'PATCH',
        token,
        body: { is_active: !tech.is_active },
      });
      setNotice(`${tech.full_name} account ${tech.is_active ? 'deactivated' : 'activated'}.`);
      setReloadKey((v) => v + 1);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to update account status.');
    } finally {
      setBusyId('');
    }
  }

  async function uploadCertification(userId: string, file: File | null) {
    if (!file) return;
    setBusyId(userId);
    setError('');
    setNotice('');
    try {
      const form = new FormData();
      form.append('file', file);
      const response = await fetch(
        `${getApiBaseUrl()}/admin/radiology-technicians/${encodeURIComponent(userId)}/certification`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}` },
          body: form,
        },
      );
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail || 'Certification upload failed.');
      }
      setNotice('Certification document uploaded securely.');
      setReloadKey((v) => v + 1);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Certification upload failed.');
    } finally {
      setBusyId('');
    }
  }

  async function fetchCertificationUrl(userId: string) {
    setBusyId(userId);
    setError('');
    try {
      const data = await api<{ download_url: string }>(
        `/admin/radiology-technicians/${encodeURIComponent(userId)}/certification-url`,
        { token },
      );
      setCertUrls((prev) => ({ ...prev, [userId]: data.download_url }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to fetch certification link.');
    } finally {
      setBusyId('');
    }
  }

  return (
    <section className="queue-panel" aria-label="Manage Radiology Technicians">
      <div className="queue-toolbar">
        <h2>Register Radiology Technician</h2>
        <button className="button button-secondary" type="button" onClick={() => setReloadKey((v) => v + 1)} disabled={loading}>
          Refresh list
        </button>
      </div>

      <form onSubmit={createTechnician} className="form-stack" style={{ marginBottom: '1.5rem' }}>
        <div className="credential-grid">
          <label>Full name<input value={fullName} onChange={(e) => setFullName(e.target.value)} required minLength={2} /></label>
          <label>Email<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
          <label>Temporary password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} /></label>
          <label>Mobile number<input value={mobileNumber} onChange={(e) => setMobileNumber(e.target.value)} required minLength={6} /></label>
          <label>Qualification<input value={qualification} onChange={(e) => setQualification(e.target.value)} placeholder="e.g. B.Sc. Medical Imaging" required minLength={2} /></label>
          <label>Hospital / Diagnostic centre<input value={diagnosticCentre} onChange={(e) => setDiagnosticCentre(e.target.value)} required minLength={2} /></label>
        </div>
        <button className="button button-primary" type="submit" disabled={creating}>
          {creating ? 'Registering…' : 'Register Technician'}
        </button>
      </form>

      <div className="queue-toolbar">
        <div className="filter-tabs" aria-label="Technician verification filter">
          {(['all', 'pending', 'approved', 'rejected'] as const).map((val) => (
            <button
              key={val}
              type="button"
              aria-pressed={filter === val}
              className={`filter-tab ${filter === val ? 'filter-tab-active' : ''}`}
              onClick={() => setFilter(val)}
            >
              {val[0].toUpperCase() + val.slice(1)}
            </button>
          ))}
        </div>
        <span className="count-label">{loading ? 'Loading…' : `${technicians.length} technicians`}</span>
      </div>

      {error && <p className="notice notice-error" role="alert">{error}</p>}
      {notice && <p className="notice notice-success" role="status">{notice}</p>}

      {loading ? (
        <div className="empty-state"><span className="spinner" />Loading radiology technicians</div>
      ) : technicians.length === 0 ? (
        <div className="empty-state"><h2>No technicians</h2><p>No radiology technicians match this filter.</p></div>
      ) : (
        <div className="request-list">
          {technicians.map((tech) => (
            <article className="request-card" key={tech.user_id}>
              <div className="request-heading">
                <div className="avatar" aria-hidden="true">{tech.full_name.slice(0, 1).toUpperCase()}</div>
                <div className="request-person">
                  <h2>{tech.full_name}</h2>
                  <p className="muted">{tech.email} · {tech.mobile_number}</p>
                </div>
                <span className={`status-pill status-${tech.verification_status}`}>{tech.verification_status}</span>
                <span className="status-pill">{tech.is_active ? 'Active' : 'Inactive'}</span>
              </div>

              <dl className="credential-grid">
                <div><dt>Qualification</dt><dd>{tech.qualification}</dd></div>
                <div><dt>Diagnostic centre</dt><dd>{tech.diagnostic_centre}</dd></div>
                <div><dt>Registered</dt><dd>{new Date(tech.created_at).toLocaleDateString()}</dd></div>
              </dl>

              <div className="verification-document">
                <label className="note-field">
                  Upload certification (PDF/PNG/JPEG)
                  <input
                    type="file"
                    accept=".pdf,image/png,image/jpeg"
                    onChange={(e) => { void uploadCertification(tech.user_id, e.target.files?.[0] ?? null); }}
                    disabled={busyId === tech.user_id}
                  />
                </label>
                {tech.certification_document_key && (
                  <div style={{ marginTop: '0.5rem' }}>
                    <button
                      type="button"
                      className="button button-secondary"
                      onClick={() => { void fetchCertificationUrl(tech.user_id); }}
                      disabled={busyId === tech.user_id}
                    >
                      Get secure certification link
                    </button>
                    {certUrls[tech.user_id] && (
                      <p className="muted"><a href={certUrls[tech.user_id]} target="_blank" rel="noreferrer noopener">Open certification document</a></p>
                    )}
                  </div>
                )}
              </div>

              <div className="review-actions">
                <label className="note-field">
                  Verification note
                  <input
                    value={notes[tech.user_id] ?? tech.reviewer_note ?? ''}
                    onChange={(e) => setNotes((prev) => ({ ...prev, [tech.user_id]: e.target.value }))}
                    placeholder="Optional verification note"
                  />
                </label>
                <div className="button-row">
                  <button
                    type="button"
                    className="button button-primary"
                    onClick={() => { void verifyTechnician(tech.user_id, 'approved'); }}
                    disabled={busyId === tech.user_id}
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    className="button button-danger"
                    onClick={() => { void verifyTechnician(tech.user_id, 'rejected'); }}
                    disabled={busyId === tech.user_id}
                  >
                    Reject
                  </button>
                  <button
                    type="button"
                    className="button button-secondary"
                    onClick={() => { void toggleActivation(tech); }}
                    disabled={busyId === tech.user_id}
                  >
                    {tech.is_active ? 'Deactivate' : 'Activate'}
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
