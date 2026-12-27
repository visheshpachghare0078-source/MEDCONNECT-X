# Person 1 — AI/ML backend and model readiness

## Mission

Make one existing ML capability work reliably in the demo. Use the Care
Navigator intent classifier as the primary model showcase; treat Smart Intake
as supporting rule-based multilingual NLP, not as a trained ML model. Do not
train a new model or use a clinical prediction feature as a product demo.

## Existing code to start from

- `backend/app/ml/care_navigator_intent_classifier.py` and
  `backend/app/ml/care_navigator_intent_data.py` — character n-gram TF-IDF +
  Linear SVM trained on synthetic app-help examples.
- `backend/app/ai/care_navigator.py` and
  `backend/app/api/v1/routes/clinical_intelligence.py` —
  `POST /api/v1/ai/care-navigator/chat`, reviewed guides, app-help guard, and
  optional LLM response.
- `docs/ai-ml/care-navigator-intent-model-card.md` — model scope, evaluation,
  limits, and rollback.
- `backend/app/ai/nlp_engine.py` and
  `backend/tests/test_clinical_intelligence.py` — rule-based Smart Intake
  extraction and multilingual tests.
- Optional secondary demo: `backend/app/ml/doctor_discovery_ranker.py`,
  `backend/app/ml/doctor_relevance_ranker.py`, and
  `backend/app/services/doctor_verification_service.py`.

## Deliverables

1. In the first 15 minutes, tell the team which features are trained ML versus
   rules/NLP. The Care Navigator classifier is the primary ML demo; Smart
   Intake is not a trained model.
2. Verify the Care Navigator endpoint with synthetic app-help questions for
   several guide topics, an uncertain question, and a clinical question that
   must be redirected.
3. Check local feature settings: `CARE_NAVIGATOR_ENABLED=true` and
   `CARE_NAVIGATOR_INTENT_MODEL_ENABLED=true`. Keep changes local; do not alter
   production settings. The approved-guide response fallback should work
   without an external LLM key. Do not require provider credentials for the
   core demo.
4. Run relevant existing backend tests and add only focused regression tests
   if the demo exposes a defect. Do not use the small synthetic evaluation as
   real-world accuracy evidence.
5. Verify Smart Intake's existing response contract before Person 2 builds on
   it. Keep unknown fields missing; do not add diagnostic or urgency output.
6. Only if the core demo is stable, verify the existing doctor search ranker
   using synthetic verified doctors and a typo query. Keep this optional and
   describe it as search relevance, not clinical suitability.

## 8-hour timebox

- **0:00–0:15:** confirm feature flags, demo model, and API contract with the
  team.
- **0:15–1:30:** run the Care Navigator and Smart Intake routes/tests; identify
  setup blockers.
- **1:30–3:30:** fix only demo-blocking backend/config issues; add focused tests.
- **3:30–5:30:** integrate with Person 2 and verify error/fallback behavior.
- **5:30–6:30:** test optional doctor ranking only if the main flow works.
- **6:30–8:00:** freeze API changes and prepare an honest model explanation for
  the pitch.

## Acceptance checklist

- The Care Navigator selects only reviewed app-help guides, abstains/falls back
  on uncertainty, and redirects clinical questions.
- The core Care Navigator flow does not depend on an external LLM credential.
- Smart Intake remains descriptive, rule-based NLP and non-diagnostic.
- Any doctor ranking is only over verified providers and never uses symptoms
  to recommend a specialty.
- Demo data is synthetic; model limits and synthetic-only evaluation are
  explained accurately.

## Out of scope

- Training a model, collecting patient data, or adding a new provider.
- Demonstrating clinical risk classification, diagnosis, urgency triage,
  treatment, or prescription recommendations.
- Broad API, ML architecture, or database rewrites.
