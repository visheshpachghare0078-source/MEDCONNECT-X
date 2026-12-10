# AI Care Navigator

The AI Care Navigator is a patient-facing app-help assistant. It explains how to
find doctors, submit connection and support requests, manage visits, message a
connected doctor, use records, and open privacy requests.

It does not answer medical questions, diagnose, recommend treatment, or read a
patient's account or health records. If a message looks clinical, the API returns
a fixed response that directs the patient to a doctor or local emergency service.

## How a reply is made

1. The authenticated patient sends a question from the mobile app.
2. When enabled, a local character n-gram TF-IDF + Linear SVM model classifies
   the question as one of the app-help topics or out of scope. It uses
   hand-written synthetic examples and does not call an external provider. If
   the model is unsure, the API uses the established keyword guide matcher. A
   high-margin out-of-scope prediction or no guide match returns a fixed scope
   message without calling the language model.
3. For a matching guide, the API attempts to remove recognizable email
   addresses and phone-like number sequences from the question and up to six
   recent turns, then sends them with the matching guide text to the configured
   LLM provider. This pattern-based removal is incomplete. The API does not load
   patient records or save a conversation transcript.
4. The API returns the reply and guide titles. If the LLM is not configured,
   unavailable, or returns an unusable response, the API returns the matching
   reviewed guide text locally instead. The app also offers a button to open the
   relevant dashboard section.

When available, the configured language model rewrites the supplied guide in
simple language; the app guide remains the source material. During provider
outages, the app shows the reviewed guide text directly. The guide names shown
under the reply are selected by the API, not invented by the model.

## Privacy and scope

The chat is held in mobile screen memory and disappears when the screen closes.
When a question matches an app-help guide, the current message and up to six
earlier turns are sent to the LLM provider configured for the backend after the
API attempts to remove recognizable email addresses and phone-like number
sequences. This does not remove names, medical details, or every identifier.
Clinical or unmatched questions are handled without calling the external LLM
provider. Patients are told not to enter symptoms, record details, or personal
identifiers. The backend does not store chat history.

The endpoint is limited to authenticated patient accounts and uses the existing
LLM per-user rate limit. Requests and answers are not intended for clinical
decision-making. The clinical-word check is a basic guardrail, not a complete
medical-content detector. The intent classifier is app navigation only; its
decision margin is not a probability and uncertain questions fall back to the
keyword matcher.

## Deployment configuration

Set these environment variables on the API service:

- `CARE_NAVIGATOR_ENABLED=true`
- `CARE_NAVIGATOR_INTENT_MODEL_ENABLED=true` to use the local intent classifier
- `LLM_API_KEY` to a key for the configured provider
- `LLM_BASE_URL` and `LLM_MODEL_NAME` if using a non-default provider or model

The Render Blueprint enables both Care Navigator flags for staging. A valid
`LLM_API_KEY` enables natural-language replies, but matched help questions still
receive local guide text when the provider is missing or unavailable. Keep the
key as a backend secret and never place it in the mobile app. Check the provider's
usage limits before testing. The local intent model and guide fallback do not
call a paid service. See the [intent model card](../ai-ml/care-navigator-intent-model-card.md)
for its synthetic-data evaluation and limitations.

## API

`POST /api/v1/ai/care-navigator/chat`

The request accepts a message and up to eight prior `user` or `assistant`
turns; the model receives at most the latest six. The response contains `answer`
and `sources`; each source can include an `action_tab` and `action_label` for the
mobile app's navigation button.
