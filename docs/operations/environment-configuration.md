# Staging and production configuration

The tracked files in `deploy/` are templates, not deployable credentials or
approved environment values:

- [`staging.env.example`](../../deploy/staging.env.example)
- [`production.env.example`](../../deploy/production.env.example)

Copy the appropriate template to an access-controlled location outside the
repository, replace every placeholder through that environment's secret manager,
and mount or inject values into the API runtime. Do not commit populated files.
The placeholders deliberately do not select a database host, proxy range,
retention period, SMTP account, ZEGOCLOUD project, or storage/scanner project for the
service owner.

Before starting with `ENVIRONMENT=staging` or `production`, configure a private
database URL, a unique high-entropy JWT signing key, a valid Fernet MFA key, the
admin origin, and the trusted proxy ranges. If document storage is enabled,
also configure a private Supabase bucket and service-role key, a reviewed
positive `MEDICAL_DOCUMENT_RETENTION_DAYS`, and a reachable private malware
scanner. The application fails readiness closed for missing production database
or scanner configuration. Leave document storage disabled until the retention
choice and provider controls are approved.

The Render blueprint declares the document-storage variables as secret-manager
or service settings, but intentionally leaves `SUPABASE_URL`,
`SUPABASE_SERVICE_ROLE_KEY`, and `MEDICAL_DOCUMENT_SCANNER_HOST` unset. Populate
them only after the private bucket and scanner are provisioned. Keep
`MEDICAL_DOCUMENT_RETENTION_DAYS=0` to leave the workflow disabled until the
retention period has been reviewed; set a positive value when enabling it.

Use a separate project, database, storage bucket, credentials, and admin origin
for staging and production. Do not promote staging secrets or patient data into
production. Keep rotations and access grants in the provider's audit trail.

The connected Supabase project is documented in
[`supabase-project-review.md`](supabase-project-review.md), but its designation
as staging or production is unresolved. The backend/API and administrator web
app have not been deployed or verified as a complete environment. Record
provider-specific evidence, reviewers, dates, and open findings in the
access-controlled release record described in
[`release-and-rollback.md`](release-and-rollback.md) and
[`production-security-review.md`](production-security-review.md).
