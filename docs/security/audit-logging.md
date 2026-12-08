# Audit logging

The API records privacy-minimized audit events for sensitive workflows. Current
events cover authentication sign-out, administrator audit-feed reads, medical-record creation and reads, medical-document uploads, malware rejections, metadata reads and download-link requests, prescription creation and reads,
doctor-verification submission, document upload, administrator document-link creation, review and reads, chat-message creation,
care-connection requests, decisions and revocation, appointment requests,
decisions and cancellation, and video-session requests.

Each event stores the actor's user ID when available, a fixed action name, a
resource type and opaque resource ID, and a UTC timestamp. Event rows do not copy
record notes, message bodies, medication details, license numbers, appointment
times, request payloads, video tokens, access tokens, IP addresses, or user-agent
strings. Collection reads record the actor and collection resource; individual
actions record the affected opaque resource ID. `auth.logged_out` records a
random access-token identifier as the session resource ID; it does not store the
bearer token.

Events are added to the same database transaction as writes. Reads of sensitive
collections commit an audit event before returning the result. Administrators
can query recent events through `GET /api/v1/admin/audit-events`; the route is
role-protected and supports bounded result size and filters for actor, action,
resource type, and an inclusive timezone-aware occurrence range. Older pages
use the last event's `occurred_at` and `id` as the `before_occurred_at` and
`before_event_id` cursor. Migration `0003_audit_events_append_only` installs
database triggers that reject event updates, deletes, and (on PostgreSQL)
truncation. The existing foreign key may still clear `actor_user_id` when its
user is deleted, preserving the event while honoring the account deletion.

The `video_session.requested` event records an eligible participant's request
before the backend contacts the video provider. It indicates a request was made;
it does not guarantee that room creation or token issuance succeeded.

This is an application-level audit trail, not a tamper-proof compliance log.
Database owners can disable triggers or alter the schema. Before production use,
restrict database ownership and schema privileges, define a retention policy,
protect backups and exports, monitor audit-write failures, and review which
actions must be audited under the product's legal and operational requirements.
