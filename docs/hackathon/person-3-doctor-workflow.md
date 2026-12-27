# Person 3 — Doctor mobile workflow and human review

## Mission

Make the existing doctor side complete the demo without inventing a new clinical
workflow. Show that provider selection, record access, appointment decisions,
and clinical review remain with the doctor and patient.

## Existing code to start from

- `mobile/lib/features/doctor/doctor_dashboard.dart` — incoming connection
  requests, connected patients, and visit workflows.
- `mobile/lib/features/records/doctor_records_screen.dart` — records for
  authorized connected patients.
- `mobile/lib/features/appointments/` — appointment booking, rescheduling,
  and status UI.
- `mobile/lib/features/doctor/clinical_copilot_modal.dart` — existing
  clinician-facing draft/review UI; inspect its current data path before use.
- `mobile/lib/repositories/care_repository.dart` — doctor directory,
  connection, and appointment access.

## Deliverables

1. Verify the current synthetic doctor account can see and accept a patient
   connection request.
2. Verify an accepted connection gives the doctor access to the patient's
   saved Smart Intake record through the existing records flow.
3. Keep original patient text and extracted NLP fields distinguishable. Make
   clear that the extraction is not an approved diagnosis or treatment plan.
4. Complete one existing appointment or follow-up action so the demo has a
   visible clinician response.
5. Preserve role, active-connection, and patient consent/access behavior.
   Coordinate any API need with Persons 1 and 4 before changing backend code.
6. Do not add a new “AI intake inbox”: the current Smart Intake endpoint
   extracts information and the mobile flow saves a patient-owned health
   record; it does not automatically route a case to a doctor.

## 8-hour timebox

- **0:00–0:30:** confirm demo accounts and map connection → record → visit flow.
- **0:30–1:30:** run the doctor dashboard and accept a synthetic connection.
- **1:30–3:30:** verify doctor access to the patient record and correct any
  demo-blocking UI issue.
- **3:30–5:00:** complete an appointment or visit follow-up using existing code.
- **5:00–6:00:** test authorization boundaries and empty/error states with
  Person 4.
- **6:00–7:00:** polish the review screen and ensure AI content is labeled.
- **7:00–8:00:** freeze changes and rehearse the doctor portion.

## Acceptance checklist

- Doctor can accept the synthetic connection and open the patient's record.
- Patient source text is visible separately from NLP output.
- Doctor retains control over any review, appointment, or care decision.
- No record is exposed without an accepted authorized connection.
- No model output is presented as clinical suitability, diagnosis, urgency, or
  treatment advice.

## Out of scope

- A new intake-to-doctor queue or backend persistence workflow.
- Unconnected patient-record access.
- Autonomous clinical decision-making or broad doctor-dashboard refactoring.
