# Medical-document storage

The API supports patient-owned PDF, JPEG, and PNG attachments to medical-record
summaries, plus doctor license proof attached to a credential-verification
request. File bytes are stored outside the relational database in the private
Supabase Storage bucket `medical-record-documents`; the database stores only an
opaque random object key and the associated record or verification request.

## Access and validation

- Patients can upload only to their own record summaries. Patients and doctors
  with a current accepted care connection can list attachments and request a
  download link. Administrators have no download route for patient attachments.
  An administrator can request a short-lived link for a doctor's license proof
  only through the doctor-verification review endpoint.
- Upload is limited to 20 MiB by default and 10 uploads per patient per hour.
  Both limits are configurable. The API checks the declared MIME type and file
  signature and accepts only PDF, JPEG, or PNG. When scanning is enabled, the
  API streams accepted bytes to a private ClamAV daemon and stores them only
  after a clean scan. A missing, timed-out, or invalid scanner response fails
  closed; infected uploads are rejected. The staging Render blueprint disables
  scanning, so use synthetic files there until a scanner is configured. The
  bucket also enforces the size and MIME allowlist.
- The API server uses `SUPABASE_SERVICE_ROLE_KEY` for storage operations. Keep
  that secret server-side: it bypasses Storage RLS, so application authorization
  checks are the access boundary. Do not add client access or public-bucket
  policies for these objects.
- Download links are generated only after the API checks the caller and record;
  they expire after 60 seconds by default (configurable from 30 to 300 seconds).
  A signed URL is a bearer credential while valid. The API does not put it in
  logs or audit events. CDN caches may outlive a token's expiry, so review the
  storage/CDN cache behavior and use object deletion for urgent revocation.
- Original filenames are discarded. Object paths are random and do not contain
  patient, doctor, or record identifiers. Audit events record upload,
  collection read, and link creation without storing file content or storage
  paths.

## Storage setup

Apply [`../../deploy/supabase/medical-document-storage.sql`](../../deploy/supabase/medical-document-storage.sql)
to the Supabase project. The bucket must exist before the SDK can upload, and
it must remain private. Supabase documents private buckets and time-limited
signed URLs in its [Storage bucket guide](https://supabase.com/docs/guides/storage/buckets/fundamentals)
and its [Python upload](https://supabase.com/docs/reference/python/storage-from-upload)
and [signed URL](https://supabase.com/docs/reference/python/storage-from-createsignedurl)
references.

Configure `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and
`MEDICAL_DOCUMENTS_BUCKET`. Outside development, also set
`MEDICAL_DOCUMENT_RETENTION_DAYS` to a reviewed positive value; the code does
not choose a legal or clinical retention period. The default maximum size is
`MEDICAL_DOCUMENT_MAX_BYTES=20971520`; the default signed-link lifetime is
`MEDICAL_DOCUMENT_SIGNED_URL_TTL_SECONDS=60`. Set
`MEDICAL_DOCUMENT_SCAN_ENABLED=true`, `MEDICAL_DOCUMENT_SCANNER_HOST`, and
`MEDICAL_DOCUMENT_SCANNER_PORT` to reach a private ClamAV service. The API
streams files using ClamAV's `INSTREAM` command. In Docker Compose, start the
scanner with `docker compose --profile security up`; its port is exposed only
inside the Compose network. ClamAV's TCP protocol has no authentication or
transport encryption, so do not publish its port or connect across an
untrusted network. Configure a current signature database, enough memory, and
scanner health monitoring before a pilot.

## Retention operation

Each upload stores `expires_at` using the configured retention period. From the
`backend/` directory, schedule the bounded operator command in the deployment
environment, for example once a day:

```sh
python -m app.cli purge-expired-medical-documents --limit 100
```

The command removes storage objects before deleting their metadata. It also
purges experimental X-ray screening images and study metadata whose
`XRAY_SCREENING_RETENTION_DAYS` period has elapsed. If any storage removal
fails, metadata remains for retry, successful deletions are committed, and the
command exits unsuccessfully so a scheduler can alert. Monitor the command's
exit status and configure the schedule only after the retention period has been
reviewed and approved for the target market. The local
implementation, bucket setup, secret delivery, scheduled execution, and restore
behavior still need deployment review before any real patient documents are
used. When document storage is configured, `/api/v1/ready` pings ClamAV and
returns not-ready until the scanner responds; `/api/v1/health` remains a
liveness-only check.

## API

- `POST /api/v1/medical-records/{medical_record_id}/documents` — patient upload
  using multipart field `file`.
- `GET /api/v1/medical-records/{medical_record_id}/documents` — metadata list
  for the record owner or a doctor with an accepted connection.
- `POST /api/v1/medical-records/{medical_record_id}/documents/{document_id}/download-link`
  — issue a short-lived link after the same access check.
- `POST /api/v1/doctor-verifications/with-document` — submit doctor credentials
  and required license proof together using multipart fields and `file`.
- `POST /api/v1/doctor-verifications/me/document` — attach proof to an older
  pending verification that was created before document uploads were added.
- `POST /api/v1/admin/doctor-verifications/{request_id}/document-link` — issue
  a short-lived link for an administrator reviewing that doctor's proof.

The medical-document purge command currently handles patient-record attachments;
it does not yet expire doctor license proof. Decide and implement a separate
retention period for credential evidence before using this workflow with real
license documents.

The API deliberately does not accept SVG, HTML, archives, office documents, or
arbitrary binary formats. ClamAV scanning detects known signatures; it does not
guarantee safety, perform content disarm and reconstruction, or replace
deployment monitoring and human incident response.
