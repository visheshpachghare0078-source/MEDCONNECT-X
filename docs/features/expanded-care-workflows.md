# Expanded care workflows

## Included in this change

- Doctors can publish repeating weekly availability blocks with an IANA timezone.
- Patients with an accepted care connection can view open 60-minute slots for up to 31 days and request a listed slot. The API checks requests against configured availability and checks confirmed conflicts.
- Patients can submit one 1–5 star rating after a confirmed visit has ended. Doctor feedback summaries expose aggregate rating and recent comments without patient names.
- Doctors can publish a visit summary against a confirmed, ended appointment. It becomes a patient-owned `visit_summary` record, is visible to the connected doctor and patient, is audit logged, and triggers a generic push notification.
- Doctors can attach PDF/JPEG/PNG documents to records belonging to patients with an active care connection. Existing private storage, scanning, access checks, and expiring download links apply.
- Confirming an appointment queues generic reminders for both participants at about 24 hours and 1 hour before the visit. `python -m app.jobs.send_appointment_reminders` dispatches due reminders and exits.

## Additional user and operations features (migration `0017_user_experience`)

- Patient and doctor preferences are stored per account: language setting, larger text, high contrast, push notifications, message notifications, and appointment reminders. Larger text and contrast affect the Flutter app. Material controls follow the selected locale; app-authored copy remains English.
- Confirmed appointments can be rescheduled by either participant. The other participant must accept or decline; requests must fit published doctor hours and avoid confirmed conflicts. Acceptance refreshes reminder schedules with a new schedule version.
- The patient doctor directory can filter doctors by an open weekday and local time.
- Care chat supports read receipts and sharing already stored, private medical documents. Document access still uses the existing participant authorization and short-lived download-link flow.
- The admin operations page shows aggregate database status, verification and appointment queues, due reminders, and failed notification counts from the previous 24 hours. It does not display patient identifiers or clinical content.
- In the visits tab, patients and doctors see the next confirmed visit. Push reminder settings are honored by the notification service.

Existing system accessibility behavior follows the device's text scaling and uses Flutter's Material localization delegates. The app's content strings are currently English; full translated app copy remains a separate localization project.

## Deployment steps

1. Back up the database and deploy Alembic revisions `0014_availability_feedback`, `0015_visit_summary_authorship`, `0016_appointment_reminders`, and `0017_user_experience` before deploying the API/mobile/admin clients that use these endpoints.
2. Configure Firebase Admin credentials on the API and the reminder job. The job needs the same `DATABASE_URL` and Firebase service-account secret file as the API. Do not put the service-account JSON in Git.
3. Create a Render Cron Job using this repository and `backend/Dockerfile`, with Docker context `backend`, command `python -m app.jobs.send_appointment_reminders`, and schedule `* * * * *` (once per minute, UTC). Add the database and Firebase environment variables and upload the Firebase secret file to the cron service too. Cron execution may incur Render charges; confirm the current plan and pricing in the Render dashboard before creating it.
4. Review cron run history and confirm FCM delivery to a test account. The worker marks a due reminder as sent before sending, so delivery outages can lose that reminder; monitor worker logs and Firebase configuration.
5. Install the refreshed mobile build and validate doctor availability filters, patient slot requests, cancellation/rescheduling and conflict behavior, summary visibility, secure attachments in records and chat, read receipts, feedback eligibility, user preferences, admin operations counts, and both reminder windows with test accounts only.

## Safety and limitations

- Feedback comments should be moderated before public display; the current endpoint is authenticated, but this change does not provide moderation tools.
- Weekly hours are stored in the timezone selected by the doctor. The current mobile editor uses `Asia/Kolkata`; update it for other practice regions before broad release.
- This is a staging/pilot implementation. It is not a clinical decision system and must not be used to make diagnosis or treatment choices.
