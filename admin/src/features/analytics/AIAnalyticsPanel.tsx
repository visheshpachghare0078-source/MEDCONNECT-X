import { useEffect, useState } from 'react';
import { api } from '../../services/api';

type SystemMetrics = {
  active_users_count: number;
  total_vitals_logged: number;
  abnormal_vitals_count: number;
  total_clinical_summaries: number;
  approved_summaries: number;
  unresolved_alerts_count: number;
  ai_features_enabled: boolean;
  dl_inference_enabled: boolean;
  doctor_discovery_ranking_enabled: boolean;
  generated_at: string;
};

export function AIAnalyticsPanel({ token }: { token: string }) {
  const [metrics, setMetrics] = useState<SystemMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function fetchAnalytics() {
      try {
        setLoading(true);
        setError(null);
        const result = await api<SystemMetrics>('/admin/ai-analytics-summary', { token });
        if (active) {
          setMetrics(result);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Failed to load AI analytics');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }
    fetchAnalytics();
    return () => {
      active = false;
    };
  }, [token]);

  if (loading) {
    return <div className="empty-state"><span className="spinner" />Loading AI Platform Telemetry…</div>;
  }

  if (error) {
    return <p className="notice notice-error" role="alert">{error}</p>;
  }

  return (
    <section className="analytics-panel" aria-label="AI Platform Overview">
      <div className="section-header">
        <h2>AI & Clinical Intelligence Telemetry</h2>
        <p className="subtitle">
          Live aggregate counts across vitals monitoring, clinician-approved summaries, and safety alerts.
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '16px', margin: '20px 0' }}>
        <div className="glass-tile" style={{ padding: '16px', borderRadius: '12px', background: 'rgba(255,255,255,0.7)', border: '1px solid rgba(0,0,0,0.08)' }}>
          <span style={{ fontSize: '13px', color: '#687f89', fontWeight: 600 }}>Total Vitals Logged</span>
          <h3 style={{ fontSize: '28px', margin: '8px 0 0 0', color: '#087e78' }}>{metrics?.total_vitals_logged ?? 0}</h3>
          <p style={{ margin: '4px 0 0 0', fontSize: '12px', color: '#888' }}>
            {metrics?.abnormal_vitals_count ?? 0} abnormal readings flagged
          </p>
        </div>

        <div className="glass-tile" style={{ padding: '16px', borderRadius: '12px', background: 'rgba(255,255,255,0.7)', border: '1px solid rgba(0,0,0,0.08)' }}>
          <span style={{ fontSize: '13px', color: '#687f89', fontWeight: 600 }}>Clinical Summaries</span>
          <h3 style={{ fontSize: '28px', margin: '8px 0 0 0', color: '#173b52' }}>{metrics?.total_clinical_summaries ?? 0}</h3>
          <p style={{ margin: '4px 0 0 0', fontSize: '12px', color: '#2e7d32' }}>
            {metrics?.approved_summaries ?? 0} Doctor Approved &amp; Signed
          </p>
        </div>

        <div className="glass-tile" style={{ padding: '16px', borderRadius: '12px', background: 'rgba(255,255,255,0.7)', border: '1px solid rgba(0,0,0,0.08)' }}>
          <span style={{ fontSize: '13px', color: '#687f89', fontWeight: 600 }}>Active Safety Warnings</span>
          <h3 style={{ fontSize: '28px', margin: '8px 0 0 0', color: metrics && metrics.unresolved_alerts_count > 0 ? '#b54745' : '#087e78' }}>
            {metrics?.unresolved_alerts_count ?? 0}
          </h3>
          <p style={{ margin: '4px 0 0 0', fontSize: '12px', color: '#888' }}>Unacknowledged clinical alerts</p>
        </div>

        <div className="glass-tile" style={{ padding: '16px', borderRadius: '12px', background: 'rgba(255,255,255,0.7)', border: '1px solid rgba(0,0,0,0.08)' }}>
          <span style={{ fontSize: '13px', color: '#687f89', fontWeight: 600 }}>Registered Accounts</span>
          <h3 style={{ fontSize: '28px', margin: '8px 0 0 0', color: '#173b52' }}>{metrics?.active_users_count ?? 0}</h3>
          <p style={{ margin: '4px 0 0 0', fontSize: '12px', color: '#888' }}>Patients, doctors &amp; operators</p>
        </div>
      </div>

      <div style={{ marginTop: '24px', padding: '16px', borderRadius: '12px', background: 'rgba(240, 247, 246, 0.8)', border: '1px solid #dce7e9' }}>
        <h4 style={{ margin: '0 0 8px 0', fontSize: '15px' }}>Runtime AI/ML Capability Status</h4>
        <ul style={{ margin: 0, paddingLeft: '20px', fontSize: '13px', color: '#444', lineHeight: 1.6 }}>
          <li>Clinical AI &amp; LLM/RAG/OCR: <strong>{metrics?.ai_features_enabled ? 'Enabled' : 'Disabled'}</strong></li>
          <li>Deep Learning Inference (ANN / LSTM): <strong>{metrics?.dl_inference_enabled ? 'Enabled' : 'Disabled'}</strong></li>
          <li>ML Doctor Discovery Ranking: <strong>{metrics?.doctor_discovery_ranking_enabled ? 'Enabled' : 'Disabled'}</strong></li>
        </ul>
      </div>
    </section>
  );
}
