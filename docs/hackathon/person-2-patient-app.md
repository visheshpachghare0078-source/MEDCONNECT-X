# Person 2 — Patient mobile experience

## Mission

Make the patient-facing AI/ML demo understandable and reliable using the
existing Flutter screens. The primary model experience is the app-help Care
Navigator; Smart Intake and doctor discovery support the broader product story.

## Existing code to start from

- `mobile/lib/features/patient/care_navigator_screen.dart` — app-help question,
  answer, and guide-source UI.
- `mobile/lib/features/patient/smart_intake_modal.dart` — rule-based NLP
  extraction and save-to-health-record flow.
- `mobile/lib/features/patient/patient_dashboard.dart` — existing patient
  navigation and entry points.
- `mobile/lib/features/patient/request_category_modal.dart` — optional
  non-clinical support-category suggestion with user confirmation.

## Deliverables

1. Run the patient app and verify the Care Navigator sends a question to
   `POST /api/v1/ai/care-navigator/chat` and renders the answer/source/action
   correctly.
2. Make the model's scope visible: app navigation only, no symptoms, medical
   advice, or personal identifiers. Show a useful state when the feature is
   disabled or the API is unavailable.
3. Keep Smart Intake as a supporting demo: show the patient's original
   statement beside extracted fields, explain that extraction is rule-based
   NLP and non-diagnostic, and preserve save-to-record behavior.
4. Do not imply Smart Intake automatically sends a task to a doctor. It saves a
   patient-owned record; existing doctor access requires an accepted care
   connection.
5. If the core Care Navigator flow is stable, verify existing doctor search
   using a synthetic query. Treat ranked results as search assistance; the
   patient chooses.
6. Coordinate shared API or response changes with Person 1 before editing
   client parsing.

## 8-hour timebox

- **0:00–0:15:** agree on the Care Navigator demo prompts and API settings.
- **0:15–1:00:** run the patient app and verify current AI entry points.
- **1:00–3:30:** fix the highest-impact Care Navigator UI issue, if any.
- **3:30–5:00:** verify Smart Intake source/result/error states.
- **5:00–6:00:** try doctor search or request-category suggestion only if the
  core demo is integrated.
- **6:00–7:00:** test on the demo device/viewport and polish labels.
- **7:00–8:00:** feature freeze and rehearse the patient portion.

## Acceptance checklist

- Patient can ask an app-help question and see the reviewed guide response.
- The screen clearly distinguishes the Care Navigator from clinical care.
- Smart Intake does not invent missing information or appear to diagnose.
- A disabled feature/API error is visible and not presented as success.
- All walkthrough data is synthetic.

## Out of scope

- Rebuilding the patient dashboard or changing authentication.
- Adding voice input, new languages, or new API contracts.
- Adding model training or showing real patient data.
