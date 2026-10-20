# User data request intake

The API provides a structured request intake and tracking path for authenticated
patients and doctors:

- `POST /api/v1/privacy/requests` accepts one of `access`, `correction`, or
  `deletion`. It deliberately accepts no free-form explanation or health details.
- `GET /api/v1/privacy/requests` returns only the caller's requests and status.
- MFA-protected administrators can list the open queue (or filter to a specific
  state) at
  `GET /api/v1/admin/privacy-requests` and update workflow state at
  `PATCH /api/v1/admin/privacy-requests/{request_id}`.
- State transitions are `received` → `in_review` → `completed` or `declined`.
  Terminal requests cannot be reopened through this API.
- Every creation and state change writes a privacy-minimized audit event with an
  opaque request ID. User intake and administrator actions have rate limits.

This is request intake and tracking only. Completing an `access` request does
not generate or deliver an export; completing a `correction` request does not
edit clinical data; completing a `deletion` request does not delete or
de-identify an account. Operators must follow an approved, identity-verified
procedure and record fulfillment evidence in the authorized incident/request
system. Never put clinical details in tickets, audit events, or support notes.

Before a real-data pilot, the product owner and qualified reviewer must approve
the notice language, market-specific response rules, identity verification,
export contents and delivery controls, clinical correction review, deletion and
legal-hold behavior, retention periods, backup disposal, and external-provider
cleanup. The implementation intentionally does not choose those policies.

Apply Alembic migration `0010_privacy_requests` before deploying this API.
