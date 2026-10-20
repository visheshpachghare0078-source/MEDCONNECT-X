import { useEffect, useState } from 'react';
import { api } from '../../services/api';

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

const PAGE_SIZE = 50;
const EMPTY_FILTERS: AuditFilters = {
  actor_user_id: '', action: '', resource_type: '', occurred_after: '', occurred_before: '',
};

function queryString(filters: AuditFilters, cursor?: AuditEvent): string {
  const params = new URLSearchParams({ limit: String(PAGE_SIZE) });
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

export function AuditLogPanel({ token, reloadKey }: { token: string; reloadKey: number }) {
  const [draftFilters, setDraftFilters] = useState<AuditFilters>(EMPTY_FILTERS);
  const [appliedFilters, setAppliedFilters] = useState<AuditFilters>(EMPTY_FILTERS);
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
    api<AuditEvent[]>(`/admin/audit-events?${queryString(appliedFilters)}`, { token })
      .then((items) => {
        if (!active) return;
        setEvents(items);
        setHasMore(items.length === PAGE_SIZE);
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : 'Unable to load audit activity.');
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [appliedFilters, reloadKey, token]);

  async function loadOlder() {
    const lastEvent = events[events.length - 1];
    if (!lastEvent || loadingMore) return;
    setLoadingMore(true);
    setError('');
    try {
      const older = await api<AuditEvent[]>(`/admin/audit-events?${queryString(appliedFilters, lastEvent)}`, { token });
      setEvents((current) => [...current, ...older]);
      setHasMore(older.length === PAGE_SIZE);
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
          <button className="button button-quiet" type="button" onClick={() => { setDraftFilters(EMPTY_FILTERS); setAppliedFilters({ ...EMPTY_FILTERS }); }}>Clear</button>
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
