import { useEffect, useState } from 'react';
import { api } from '../../services/api';

type Summary = {
  database: string;
  pending_doctor_verifications: number | null;
  appointments: Record<string, number> | null;
  due_reminders: number | null;
  failed_notifications_24h: number | null;
  generated_at: string;
};

export function OperationsPanel({ token, reloadKey }: { token: string; reloadKey: number }) {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    api<Summary>('/admin/operations-summary', { token })
      .then((result) => { if (active) setSummary(result); })
      .catch((reason: unknown) => { if (active) setError(reason instanceof Error ? reason.message : 'Unable to load operations summary.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [reloadKey, token]);

  const card = (label: string, value: string | number, note?: string) => (
    <article className="request-card ops-card" key={label}>
      <p className="eyebrow">{label}</p><strong>{value}</strong>{note && <p className="muted">{note}</p>}
    </article>
  );

  return <section className="queue-panel" aria-label="Operations summary" aria-busy={loading}>
    {error && <p className="notice notice-error" role="alert">{error}</p>}
    {loading ? <div className="empty-state" role="status">Loading service summary…</div> : summary && <>
      <div className="ops-grid">
        {card('Database', summary.database)}
        {card('Pending doctor reviews', summary.pending_doctor_verifications ?? '—')}
        {card('Appointments needing response', summary.appointments?.pending ?? '—')}
        {card('Confirmed appointments', summary.appointments?.confirmed ?? '—')}
        {card('Due reminders', summary.due_reminders ?? '—', 'Scheduled but not yet processed')}
        {card('Failed notifications · 24h', summary.failed_notifications_24h ?? '—')}
      </div>
      <p className="privacy-note">Aggregate operational counts only. No patient identifiers, message content, or clinical record details are shown. Updated {new Date(summary.generated_at).toLocaleString()}.</p>
    </>}
  </section>;
}
