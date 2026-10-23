# Expanded care workflows

## Included in this change

- Doctors can publish repeating weekly availability blocks with an IANA timezone.
- Patients with an accepted care connection can view open 60-minute slots for up to 31 days and request a listed slot. The API checks requests against configured availability and checks confirmed conflicts.
- Patients can submit one 1–5 star rating after a confirmed visit has ended. Doctor feedback summaries expose aggregate rating and recent comments without patient names.
- Doctors can publish a visit summary against a confirmed, ended appointment. It becomes a patient-owned `visit_summary` record, is visible to the connected doctor and patient, is audit logged, and triggers a generic push notification.
- Doctors can attach PDF/JPEG/PNG documents to records belonging to patients with an active care connection. Existing private storage, scanning, access checks, and expiring download links apply.
- Confirming an appointment queues generic reminders for both participants at about 24 hours and 1 hour before the visit. `python -m app.jobs.send_appointment_reminders` dispatches due reminders and exits.

Existing system accessibility behavior follows the device's text scaling and uses Flutter's Material localization delegates. The app's content strings are currently English; full translated app copy remains a separate localization project.

## Deployment steps

1. Back up the database and deploy Alembic revisions `0014_availability_feedback`, `0015_visit_summary_authorship`, and `0016_appointment_reminders` before deploying the API/mobile clients that use these endpoints.
2. Configure Firebase Admin credentials on the API and the reminder job. The job needs the same `DATABASE_URL` and Firebase service-account secret file as the API. Do not put the service-account JSON in Git.
3. Create a Render Cron Job using this repository and `backend/Dockerfile`, with Docker context `backend`, command `python -m app.jobs.send_appointment_reminders`, and schedule `* * * * *` (once per minute, UTC). Add the database and Firebase environment variables and upload the Firebase secret file to the cron service too. Cron execution may incur Render charges; confirm the current plan and pricing in the Render dashboard before creating it.
4. Review cron run history and confirm FCM delivery to a test account. The worker marks a due reminder as sent before sending, so delivery outages can lose that reminder; monitor worker logs and Firebase configuration.
5. Install the refreshed mobile build and validate doctor availability, patient slot requests, cancellation/conflict behavior, summary visibility, secure attachments, feedback eligibility, and both reminder windows with test accounts only.

## Safety and limitations

- Feedback comments should be moderated before public display; the current endpoint is authenticated, but this change does not provide moderation tools.
- Weekly hours are stored in the timezone selected by the doctor. The current mobile editor uses `Asia/Kolkata`; update it for other practice regions before broad release.
- This is a staging/pilot implementation. It is not a clinical decision system and must not be used to make diagnosis or treatment choices.
