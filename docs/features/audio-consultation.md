# Chat voice messages and consultation drafts

Patients and doctors can exchange AAC-LC M4A voice notes in an accepted care
chat. The mobile app records on-device and sends the note when stopped. The
recorder automatically sends at three minutes; the backend enforces a 2 MiB
upload limit. The audio is currently stored inline in the chat message row as
base64 data.

## Optional transcription and SOAP draft flow

1. A connected doctor opens AI Copilot and chooses a patient voice message from
   that connection's chat history.
2. The app asks before the audio is sent to the configured transcription
   provider. The backend rechecks the doctor's active connection and records a
   metadata-only audit event before forwarding the bytes.
3. The doctor reviews and can edit the returned transcript.
4. The app asks before transcript text is sent to the configured language model.
   If AI features or the LLM are not configured, the backend uses its local
   rules-based fallback and identifies the draft method in its response.
5. The SOAP draft fills the editable clinical copilot fields. It is not a saved
   or approved clinical summary until the doctor submits and approves the
   separate clinical-summary workflow.

The transcription endpoint is disabled by default. Configure the following
backend environment variables only after the chosen provider and data handling
terms have been reviewed for the target environment:

- `AUDIO_TRANSCRIPTION_ENABLED=true`
- `AUDIO_TRANSCRIPTION_API_KEY` (server-side secret)
- Optional `AUDIO_TRANSCRIPTION_BASE_URL`
- Optional `AUDIO_TRANSCRIPTION_MODEL` (defaults to `whisper-1`)
- Optional `AUDIO_TRANSCRIPTION_TIMEOUT_SECONDS`
- Optional `AUDIO_TRANSCRIPTION_USER_RATE_LIMIT` and
  `AUDIO_TRANSCRIPTION_USER_RATE_WINDOW_SECONDS`

### Render setup

The staging API is defined in the root `render.yaml` as
`medconnect-x-staging-api`. After deploying the code containing this blueprint,
open that service in the Render Dashboard, select **Environment**, and add or
update:

- `AUDIO_TRANSCRIPTION_ENABLED` = `true`
- `AUDIO_TRANSCRIPTION_API_KEY` = the transcription provider key (secret)

Keep the key in Render's environment settings; do not commit it or put it in a
mobile app. Save the changes and deploy the service so the new environment is
loaded. Leave the feature disabled if no provider key is configured. The
existing `LLM_API_KEY` setting is separate and is used for generating the SOAP
draft after transcript review.

The transcription and LLM providers receive health-related audio or transcript
text only after the doctor confirms in the mobile app. Provider data retention,
regional handling, and compliance terms remain the responsibility of the
deployment owner. Transcription may misrecognize names, symptoms, medications,
and quantities. The clinician must compare the transcript and every generated
field with the source and patient record; no confidence percentage is shown as
though it were calibrated accuracy.

## API

- `POST /api/v1/connections/{connection_id}/audio-messages` uploads a voice note.
- `GET /api/v1/connections/{connection_id}/audio-messages/{message_id}` plays an
  authorized voice note.
- `POST /api/v1/connections/{connection_id}/audio-messages/{message_id}/transcript`
  transcribes a patient voice note for an authorized doctor.
- `POST /api/v1/ai/audio-consultation-summary` returns an unsigned SOAP-style
  draft from reviewed transcript text.
