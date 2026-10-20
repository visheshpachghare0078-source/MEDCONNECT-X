# Security and privacy incident response

**Status:** response procedure draft. Assign named on-call roles, escalation
contacts, provider contacts, and market-specific notification decisions before a
pilot. This document does not determine legal reporting deadlines or replace a
qualified privacy/security review.

## Roles

| Role | Responsibility | Assigned person / contact |
| --- | --- | --- |
| Incident lead | Owns severity, coordination, timeline, and closure decision. | Pending |
| Security/operator lead | Contains access, preserves technical evidence, restores service. | Pending |
| Privacy/legal reviewer | Determines affected data, obligations, and communications with qualified counsel. | Pending |
| Clinical/product lead | Assesses care disruption and safe user-facing guidance. | Pending |
| Communications owner | Sends approved messages through the incident lead. | Pending |

One person may hold multiple roles for a small pilot, but the incident lead must
be reachable. Maintain contacts in an access-controlled location outside this
repository.

## Response steps

1. **Report and triage.** Record the reporter, first observed time, affected
   service, suspected data categories, and immediate user/care impact. Classify
   the issue using the organization's approved severity scheme. If there is
   credible risk to patient safety or unauthorized health-data access, page the
   incident lead immediately.
2. **Preserve evidence.** Capture timestamps, deployment digests, relevant
   request IDs, provider event IDs, and scoped audit/ingress signals in an
   access-controlled incident record. Do not copy medical content, bearer
   tokens, signed URLs, passwords, or raw database exports into tickets or chat.
3. **Contain.** The operator may block affected ingress paths, disable a
   compromised account, revoke access tokens, rotate exposed keys, or suspend an
   external integration when authorized by the incident lead. Preserve the
   previous configuration and record each action/time. Avoid destructive cleanup
   until evidence and affected data are understood.
4. **Assess scope.** Identify affected versions, accounts/roles, data categories,
   storage objects, integrations, and duration. Review privacy-minimized audit
   records and restricted provider/ingress logs. Document uncertainty and
   missing telemetry; do not infer that an absent event proves no access.
5. **Protect users and care.** The clinical/product lead identifies any
   interrupted appointment, messaging, or record-access workflow and prepares
   safe service-status guidance that does not disclose another patient's data.
6. **Decide notifications.** The privacy/legal reviewer determines if, when,
   how, and to whom notices are required under the approved market and contracts.
   Record the decision and approver. Do not invent a deadline from this draft.
7. **Eradicate and recover.** Fix the root cause, review affected credentials,
   deploy through the release gates, and restore from a known-good backup only
   under the recovery runbook. Verify authorization, readiness, monitoring, and
   rollback conditions before resuming affected workflows.
8. **Close and learn.** Record user impact, timeline, evidence references,
   decisions, containment, recovery, unresolved risk, and corrective actions
   with owners/dates. Hold a post-incident review and update threat models,
   runbooks, alerts, and training.

## Incident record template

| Field | Entry |
| --- | --- |
| Incident ID / lead | Pending |
| Detected / contained / recovered (UTC) | Pending |
| Affected systems and release digests | Pending |
| Data categories / users potentially affected | Pending; no patient content |
| Evidence references and access controls | Pending |
| Decisions, approvers, and notification rationale | Pending |
| User/care impact and support actions | Pending |
| Root cause and corrective actions / owners / dates | Pending |

Conduct a tabletop exercise with synthetic scenarios before real patient data
is used; attach attendance and follow-up evidence in the controlled operations
record.
