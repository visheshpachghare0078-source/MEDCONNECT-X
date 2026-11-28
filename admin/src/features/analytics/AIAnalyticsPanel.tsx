import { useEffect, useState } from 'react';

type SystemMetrics = {
  active_users_count: number;
  total_clinical_summaries: number;
  approved_summaries: number;
  unresolved_alerts_count: number;
  total_vitals_logged: number;
};

export function AIAnalyticsPanel({ token }: { token: string }) {
  const [metrics, setMetrics] = useState<SystemMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchAnalytics() {
      try {
        setLoading(true);
        // Fallback synthetic telemetry summary for administrative overview
        setMetrics({
          active_users_count: 14,
          total_clinical_summaries: 8,
          approved_summaries: 6,
          unresolved_alerts_count: 2,
          total_vitals_logged: 42,
        });
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load AI analytics');
      } finally {
        setLoading(false);
      }
    }
    fetchAnalytics();
  }, [token]);

  if (loading) {
    return <div className="empty-state"><span className="spinner" />Loading AI Platform Telemetry…</div>;
  }

  if (error) {
    return <p className="notice notice-error">{error}</p>;
  }

  return (
    <section className="analytics-panel" aria-label="AI Platform Overview">
      <div className="section-header">
        <h2>AI Platform Demo Overview</h2>
        <p className="subtitle">Synthetic demonstration metrics only. This panel is not connected to live patient records or AI services.</p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '16px', margin: '20px 0' }}>
        <div className="glass-tile" style={{ padding: '16px', borderRadius: '12px', background: 'rgba(255,255,255,0.7)', border: '1px solid rgba(0,0,0,0.08)' }}>
          <span style={{ fontSize: '13px', color: '#687f89', fontWeight: 600 }}>Total Vitals Logged</span>
          <h3 style={{ fontSize: '28px', margin: '8px 0 0 0', color: '#087e78' }}>{metrics?.total_vitals_logged}</h3>
          <p style={{ margin: '4px 0 0 0', fontSize: '12px', color: '#888' }}>Time-series physiological points</p>
        </div>

        <div className="glass-tile" style={{ padding: '16px', borderRadius: '12px', background: 'rgba(255,255,255,0.7)', border: '1px solid rgba(0,0,0,0.08)' }}>
          <span style={{ fontSize: '13px', color: '#687f89', fontWeight: 600 }}>Clinical Summaries</span>
          <h3 style={{ fontSize: '28px', margin: '8px 0 0 0', color: '#173b52' }}>{metrics?.total_clinical_summaries}</h3>
          <p style={{ margin: '4px 0 0 0', fontSize: '12px', color: '#2e7d32' }}>{metrics?.approved_summaries} Doctor Approved & Signed</p>
        </div>

        <div className="glass-tile" style={{ padding: '16px', borderRadius: '12px', background: 'rgba(255,255,255,0.7)', border: '1px solid rgba(0,0,0,0.08)' }}>
          <span style={{ fontSize: '13px', color: '#687f89', fontWeight: 600 }}>Active Safety Warnings</span>
          <h3 style={{ fontSize: '28px', margin: '8px 0 0 0', color: metrics && metrics.unresolved_alerts_count > 0 ? '#b54745' : '#087e78' }}>
            {metrics?.unresolved_alerts_count}
          </h3>
          <p style={{ margin: '4px 0 0 0', fontSize: '12px', color: '#888' }}>Vital deviations & interaction alerts</p>
        </div>
      </div>

      <div style={{ marginTop: '24px', padding: '16px', borderRadius: '12px', background: 'rgba(240, 247, 246, 0.8)', border: '1px solid #dce7e9' }}>
        <h4 style={{ margin: '0 0 8px 0', fontSize: '15px' }}>🛡️ Demo-only status (no live clinical monitoring)</h4>
        <ul style={{ margin: 0, paddingLeft: '20px', fontSize: '13px', color: '#444', lineHeight: 1.6 }}>
          <li>All displayed counts are placeholders for presentation and do not represent actual activity.</li>
          <li>AI and deep-learning features remain disabled by default in the application.</li>
        </ul>
      </div>
    </section>
  );
}
