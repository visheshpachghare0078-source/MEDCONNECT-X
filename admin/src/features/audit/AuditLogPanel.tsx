import { useEffect, useRef, useState, type FormEvent } from 'react';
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
  if (filters.occurred_after) params.set('occurred_after', filters.occurred_after);
  if (filters.occurred_before) params.set('occurred_before', filters.occurred_before);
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
  const requestVersion = useRef(0);

  useEffect(() => {
    let active = true;
    const version = ++requestVersion.current;
    setLoading(true);
    setLoadingMore(false);
    setError('');
    setEvents([]);
    setHasMore(false);
    api<AuditEvent[]>(`/admin/audit-events?${queryString(appliedFilters)}`, { token })
      .then((items) => {
        if (!active || version !== requestVersion.current) return;
        setEvents(items);
        setHasMore(items.length === PAGE_SIZE);
      })
      .catch((reason: unknown) => {
        if (active && version === requestVersion.current) {
          setError(reason instanceof Error ? reason.message : 'Unable to load audit log.');
        }
      })
      .finally(() => {
        if (active && version === requestVersion.current) setLoading(false);
      });
    return () => { active = false; };
  }, [appliedFilters, reloadKey, token]);

  async function loadOlder() {
    const lastEvent = events[events.length - 1];
    if (!lastEvent || loadingMore || !hasMore) return;
    const version = requestVersion.current;
    setLoadingMore(true);
    setError('');
    try {
      const older = await api<AuditEvent[]>(`/admin/audit-events?${queryString(appliedFilters, lastEvent)}`, { token });
      if (version !== requestVersion.current) return;
      setEvents((current) => [...current, ...older]);
      setHasMore(older.length === PAGE_SIZE);
    } catch (reason) {
      if (version === requestVersion.current) {
        setError(reason instanceof Error ? reason.message : 'Unable to load older audit events.');
      }
    } finally {
      if (version === requestVersion.current) setLoadingMore(false);
    }
  }

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const afterDate = draftFilters.occurred_after ? new Date(draftFilters.occurred_after) : null;
    const beforeDate = draftFilters.occurred_before ? new Date(draftFilters.occurred_before) : null;
    if (
      (afterDate && Number.isNaN(afterDate.getTime()))
      || (beforeDate && Number.isNaN(beforeDate.getTime()))
    ) {
      setError('Enter valid start and end times.');
      return;
    }
    if (afterDate && beforeDate && afterDate > beforeDate) {
      setError('The start time must be before or equal to the end time.');
      return;
    }
    requestVersion.current += 1;
    setError('');
    setAppliedFilters({
      ...draftFilters,
      occurred_after: afterDate?.toISOString() ?? '',
      occurred_before: beforeDate?.toISOString() ?? '',
    });
  }

  function clearFilters() {
    requestVersion.current += 1;
    setDraftFilters(EMPTY_FILTERS);
    setAppliedFilters({ ...EMPTY_FILTERS });
    setError('');
  }

  function updateFilter<K extends keyof AuditFilters>(key: K, value: AuditFilters[K]) {
    setDraftFilters((current) => ({ ...current, [key]: value }));
  }

  return (
    <section className="queue-panel audit-panel" aria-label="Audit log" aria-busy={loading || loadingMore}>
      <form className="audit-filters" aria-label="Filter audit events" onSubmit={applyFilters}>
        <label htmlFor="audit-actor-id">Actor ID<input id="audit-actor-id" value={draftFilters.actor_user_id} onChange={(event) => updateFilter('actor_user_id', event.target.value)} maxLength={64} /></label>
        <label htmlFor="audit-action">Action<input id="audit-action" value={draftFilters.action} onChange={(event) => updateFilter('action', event.target.value)} maxLength={80} placeholder="e.g. medical_record.created" /></label>
        <label htmlFor="audit-resource-type">Resource type<input id="audit-resource-type" value={draftFilters.resource_type} onChange={(event) => updateFilter('resource_type', event.target.value)} maxLength={80} placeholder="e.g. appointment" /></label>
        <label htmlFor="audit-occurred-after">From<input id="audit-occurred-after" type="datetime-local" value={draftFilters.occurred_after} onChange={(event) => updateFilter('occurred_after', event.target.value)} /></label>
        <label htmlFor="audit-occurred-before">To<input id="audit-occurred-before" type="datetime-local" value={draftFilters.occurred_before} onChange={(event) => updateFilter('occurred_before', event.target.value)} /></label>
        <div className="audit-filter-actions">
          <button className="button button-primary" type="submit" aria-label="Apply audit log filters">Apply filters</button>
          <button className="button button-quiet" type="button" onClick={clearFilters}>Clear filters</button>
        </div>
      </form>
      <p className="audit-privacy-note">This view contains audit metadata only. Clinical content, credentials, and request payloads are not included.</p>
      {error && <p className="notice notice-error" role="alert">{error}</p>}
      {loading ? <div className="empty-state" role="status" aria-live="polite"><span className="spinner" aria-hidden="true" />Loading audit log</div> : events.length === 0 ? error ? null : (
        <div className="empty-state" role="status" aria-live="polite"><span className="empty-icon" aria-hidden="true">✓</span><h2>No matching events</h2><p>Try a wider time range or clear the filters.</p></div>
      ) : (
        <div className="audit-table-scroll" role="region" aria-label="Audit event results; scroll horizontally to see all columns" tabIndex={0}>
          <table className="audit-table" role="table">
            <caption className="visually-hidden">Audit event metadata</caption>
            <thead role="rowgroup"><tr role="row"><th scope="col" role="columnheader">Occurred</th><th scope="col" role="columnheader">Actor ID</th><th scope="col" role="columnheader">Action</th><th scope="col" role="columnheader">Resource type</th><th scope="col" role="columnheader">Resource ID</th></tr></thead>
            <tbody role="rowgroup">{events.map((event) => (
              <tr key={event.id} role="row">
                <td role="cell" data-label="Occurred">{new Date(event.occurred_at).toLocaleString()}</td>
                <td role="cell" data-label="Actor ID"><code>{event.actor_user_id ?? '—'}</code></td>
                <td role="cell" data-label="Action"><span className="audit-action">{event.action}</span></td>
                <td role="cell" data-label="Resource type">{event.resource_type}</td>
                <td role="cell" data-label="Resource ID"><code>{event.resource_id ?? '—'}</code></td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {loadingMore && <p className="audit-loading-more" role="status" aria-live="polite">Loading more audit events…</p>}
      {!loading && events.length > 0 && hasMore && <div className="load-older"><button className="button button-secondary" type="button" onClick={loadOlder} disabled={loadingMore} aria-label="Load more audit events">{loadingMore ? 'Loading…' : 'Load more'}</button></div>}
    </section>
  );
}
