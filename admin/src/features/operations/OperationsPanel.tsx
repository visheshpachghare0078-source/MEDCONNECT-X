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

export function OperationsPanel({
  token,
  reloadKey,
  onNavigateTab,
}: {
  token: string;
  reloadKey: number;
  onNavigateTab?: (tab: 'verification' | 'audit' | 'privacy' | 'ai_analytics') => void;
}) {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [lastRefreshed, setLastRefreshed] = useState<Date>(new Date());

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    api<Summary>('/admin/operations-summary', { token })
      .then((result) => {
        if (active) {
          setSummary(result);
          setLastRefreshed(new Date());
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setError(reason instanceof Error ? reason.message : 'Unable to load operations summary.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [reloadKey, token]);

  useEffect(() => {
    if (!autoRefresh) return;
    const interval = setInterval(() => {
      api<Summary>('/admin/operations-summary', { token })
        .then((result) => {
          setSummary(result);
          setLastRefreshed(new Date());
        })
        .catch(() => {});
    }, 15000);
    return () => clearInterval(interval);
  }, [autoRefresh, token]);

  const card = (label: string, value: string | number, note?: string, highlight?: boolean) => (
    <article
      className={`request-card ops-card ${highlight ? 'ops-card-highlight' : ''}`}
      key={label}
      style={{
        padding: '16px',
        borderRadius: '12px',
        background: highlight ? 'rgba(8, 126, 120, 0.05)' : undefined,
        border: highlight ? '1px solid #087e78' : undefined,
      }}
    >
      <p className="eyebrow" style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
        {label}
      </p>
      <strong style={{ fontSize: '24px', display: 'block', margin: '4px 0' }}>{value}</strong>
      {note && <p className="muted" style={{ margin: 0, fontSize: '12px' }}>{note}</p>}
    </article>
  );

  return (
    <section className="queue-panel" aria-label="Operations summary" aria-busy={loading}>
      <div className="queue-toolbar" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <span className="status-pill status-approved" style={{ fontSize: '12px', padding: '4px 10px' }}>
            System Operational
          </span>
          <span className="muted" style={{ fontSize: '12px' }}>
            Updated {lastRefreshed.toLocaleTimeString()}
          </span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <label style={{ fontSize: '12px', display: 'flex', alignItems: 'center', gap: '6px', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
            />
            Auto-refresh (15s)
          </label>
        </div>
      </div>

      {error && <p className="notice notice-error" role="alert">{error}</p>}

      {loading && !summary ? (
        <div className="empty-state" role="status">
          <span className="spinner" /> Loading service telemetry and summary…
        </div>
      ) : summary ? (
        <>
          <div
            className="ops-grid"
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
              gap: '14px',
              margin: '16px 0',
            }}
          >
            {card('Database Engine', summary.database, 'PostgreSQL connected', true)}
            {card(
              'Pending Doctor Reviews',
              summary.pending_doctor_verifications ?? '0',
              (summary.pending_doctor_verifications ?? 0) > 0 ? 'Requires administrative action' : 'Queue clear',
              (summary.pending_doctor_verifications ?? 0) > 0
            )}
            {card('Appointments Needing Response', summary.appointments?.pending ?? '0', 'Awaiting doctor confirmation')}
            {card('Confirmed Appointments', summary.appointments?.confirmed ?? '0', 'Scheduled active visits')}
            {card('Due Reminders', summary.due_reminders ?? '0', 'Scheduled notifications queue')}
            {card(
              'Failed Notifications (24h)',
              summary.failed_notifications_24h ?? '0',
              (summary.failed_notifications_24h ?? 0) > 0 ? 'Delivery issues flagged' : 'Zero failures reported'
            )}
          </div>

          {(summary.pending_doctor_verifications ?? 0) > 0 && onNavigateTab && (
            <div
              style={{
                marginTop: '16px',
                padding: '12px 16px',
                borderRadius: '8px',
                background: '#eef8f7',
                border: '1px solid #cce8e6',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
              }}
            >
              <span style={{ fontSize: '13px', color: '#065753', fontWeight: 600 }}>
                ⚠️ There are {summary.pending_doctor_verifications} doctor verifications awaiting your review.
              </span>
              <button
                className="button button-primary"
                style={{ padding: '6px 14px', fontSize: '12px' }}
                onClick={() => onNavigateTab('verification')}
              >
                Go to Verification Queue →
              </button>
            </div>
          )}

          <p className="privacy-note" style={{ marginTop: '20px' }}>
            Aggregate operational counts only. No patient identifiers, message content, or clinical record details are
            shown. Telemetry timestamp: {new Date(summary.generated_at).toLocaleString()}.
          </p>
        </>
      ) : null}
    </section>
  );
}
