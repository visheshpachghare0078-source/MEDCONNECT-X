# MEDCONNECT X

**MEDCONNECT X** is an AI/ML-enabled healthcare communication and care-coordination platform that unifies **patients**, **doctors**, and **clinic administrators** into a single connected system—eliminating manual intake, fragmented messaging, and disconnected clinical workflows.

> **Live Staging Deployment**
> - **Backend API:** `https://medconnect-x-staging-api.onrender.com/api/v1` (Swagger docs at `/docs`)
> - **Admin Portal:** `https://medconnect-x-staging-admin.onrender.com`

---

## System Architecture

```mermaid
flowchart LR
    subgraph Clients["Client Applications"]
        M["Flutter Mobile App\n(Patient & Doctor)"]
        A["React Admin Portal\n(Operations & AI Telemetry)"]
    end

    subgraph Backend["FastAPI Modular Monolith (Render / Docker)"]
        API["REST & WebSocket API\n(/api/v1)"]
        AUTH["JWT Auth, RBAC & Admin MFA"]
        CHAT["Realtime Chat Broker\n(Redis / In-Memory WS)"]
        AI["Hybrid AI / NLP / OCR / RAG\n(NLPEngine, LLMClient, ChromaDB)"]
        ML["ML & Medical Imaging\n(scikit-learn, TorchXRayVision, MONAI)"]
        SAFE["Hybrid Safety Engine\n(Vitals, Brand-Aware Drug & Allergy Rules + LLM)"]
    end

    subgraph Data["Managed Infrastructure"]
        DB["Supabase PostgreSQL\n(30 Alembic Migrations)"]
        ST["Supabase Private Storage\n(Medical Docs, X-ray, CT & Photos)"]
        LLM["Gemini / OpenAI-Compatible LLM"]
        AV["ClamAV Scanner\n(Fail-Closed in Local Docker)"]
    end

    M -->|HTTPS / WSS| API
    A -->|HTTPS| API
    API --> AUTH
    API --> CHAT
    API --> AI
    API --> ML
    API --> SAFE
    AI --> LLM
    SAFE --> LLM
    API --> DB
    API --> ST
    API --> AV
```

---

## AI-Assisted Clinical Workflow

```mermaid
sequenceDiagram
    participant P as Patient (Mobile)
    participant API as FastAPI + Hybrid AI/Safety
    participant D as Doctor (Mobile)
    participant AD as Admin (Web)

    P->>API: Natural language symptoms (EN / HI / MR)
    API-->>P: Structured intake, red flags & missing-info prompts
    P->>API: Upload Lab Report image (EN / HI / MR)
    API-->>P: Simple-language highlights & doctor discussion points
    P->>API: Book appointment with optional visit reason
    API-->>D: Conflict-checked visit ranked by clinical priority
    D->>API: Check drug-drug & allergy safety (brands + LLM)
    API-->>D: AI + Rules / Local Rules alerts & disclaimer
    D->>API: Experimental X-ray / CT screening (Docker, opt-in)
    API-->>D: Model attention / review status (radiologist required)
    D->>API: Generate & approve Clinical Summary
    API-->>AD: Live aggregate AI, privacy & safety telemetry
```

---

## AI, Machine Learning & Imaging Capabilities

All clinical AI/ML features are strictly **decision-support or research-only** behind explicit service boundaries—never autonomous diagnoses. The **AI Care Navigator** is limited to non-clinical app help and does not provide medical advice.

| Domain | Module | Technique / Model | API Endpoint | UI Integration |
|---|---|---|---|---|
| **Multilingual Smart Intake (Hybrid)** | `backend/app/ai/nlp_engine.py` | **LLM + deterministic rules** with 22+ symptom categories, red-flag detection, and pre-/post-positioned negation across **English, Hindi & Marathi** | `POST /api/v1/ai/smart-intake` | `SmartIntakeModal` (Patient, with quick-fill chips) |
| **Medication Safety (Hybrid)** | `backend/app/safety/safety_engine.py` | **LLM + expanded rules**: brand-to-generic normalization (`Ecosprin`, `Brufen`, `Voveran`, `Crocin`, `Augmentin`, etc.), 15 high-risk interaction pairs, 8 allergy cross-reactivity classes, deduplication & safe fallback | `POST /api/v1/safety/check-medications` | `MedicationSafetyModal` (Patient & Doctor; `AI + Rules` / `Local Rules` badge) |
| **Lab Report OCR (Plain Language)** | `backend/app/ai/ocr_engine.py`, `backend/app/ai/multimodal_agent.py` | Image preprocessing (`PIL` / `numpy`) + Tesseract OCR + simple-language explanations in **EN / HI / MR** using lab-provided ranges (`CRITICAL`, `HIGH`/`LOW`, `NORMAL`) | `POST /api/v1/ocr/analyze-lab-report?locale=en\|hi\|mr` | `LabReportOcrModal` (Patient & Doctor) |
| **Clinical Copilot & LLM** | `backend/app/ai/llm_client.py` | Structured JSON synthesis via Gemini (`gemini-3.1-flash-lite`) / OpenAI-compatible client with schema injection, retries & fail-safe fallback | `POST /api/v1/ai/synthetic-summary`, `/clinical-summaries` | `ClinicalCopilotModal` (Doctor approval) |
| **AI Care Navigator** | `backend/app/ml/care_navigator_intent_classifier.py`, `backend/app/ai/care_navigator.py` | Character n-gram TF-IDF + Linear SVM selects reviewed app-help guides; keyword fallback + grounded LLM responses; redacts common email/phone patterns | `POST /api/v1/ai/care-navigator/chat` | Patient dashboard → AI Care Navigator |
| **Medical RAG Search** | `backend/app/ai/rag_engine.py` | **ChromaDB** vector store with chunking and patient-isolated metadata retrieval | `POST /api/v1/rag/knowledge-search` | Backend API |
| **Experimental Chest X-ray Screening** | `backend/app/services/xray_screening_service.py` | TorchXRayVision DenseNet-121 pretrained research model with visual attention highlight & plain-language summary; **disabled by default and blocked in production** | `/api/v1/xray-screening/*` | Doctor dashboard → X-ray (requires approved connection & radiologist review) |
| **Experimental 3D CT Screening** | `backend/app/services/ct_screening_service.py` | **MONAI** `lung_nodule_ct_detection` (`v0.6.9`, Apache-2.0) for NIfTI (`.nii`/`.nii.gz`) volumes + 2D JPEG/PNG key-slice storage & signed preview; **local Docker opt-in (`INSTALL_CT_DEPS=true`), disabled on Render & blocked in production** | `/api/v1/ct-screening/*` | Doctor dashboard → CT |
| **Vital Anomaly Detection** | `backend/app/ml/predictive_analytics.py` | Baseline **Z-score** outlier detection (`z > 2.5`) + cardiovascular risk scoring | `GET /api/v1/patients/{id}/analytics/anomaly-detection` | `VitalsTrackerCard` (Patient) |
| **ML Doctor Ranking** | `backend/app/ml/doctor_discovery_ranker.py` | **TF-IDF character n-grams** (`2–5`) + cosine similarity for spelling-tolerant doctor search | `GET /api/v1/doctors` | Patient Doctor Discovery |
| **Clinical ML Pipeline** | `backend/app/ml/clinical_ml_pipeline.py` | **scikit-learn** supervised (LogReg, RF, GBDT, SVM, DT) & unsupervised (K-Means, DBSCAN, PCA) | `POST /api/v1/ml/train-and-evaluate`, `/ml/cluster-cohort` | Backend API |
| **Deep Learning Risk Experiment** | `backend/app/ml/deep_learning_engine.py` | PyTorch architectures without trained weights; **disabled in staging and production** | `POST /api/v1/dl/evaluate-risk-ann`, `/dl/evaluate-vitals-sequence-lstm` | Backend API (disabled) |

---

## Core Platform Features

- **Accounts, RBAC & Security:** JWT authentication with token revocation, role-based access (`patient`, `doctor`, `admin`), admin TOTP MFA, rate limiting, and append-only audit logging. Every user receives a unique `UUID` (`users.id`) and unique email on signup; verified doctors store their medical `license_number`.
- **Verified Doctor Discovery:** Credential verification workflow (`pending` / `approved` / `rejected`), specialty quick-filters, profile modal (`DoctorProfileModal`), and recurring weekly availability slots.
- **Care Connections & Priority Appointments:** Patient-doctor connection requests, slot-based booking with **409 conflict detection**, optional **visit reason**, and doctor dashboard **priority sorting** (`Urgent` / `High` / `Normal`) using reason urgency, clinical alerts, and recent abnormal vitals.
- **Real-Time Care Communication:** Authenticated WebSocket chat with Redis pub/sub broker (`RedisChatBroker` / `InMemoryChatBroker`), typing indicators, read/delivered receipts, and ZegoCloud video consultations.
- **Medical Records, Prescriptions & Reminders:** Structured health timeline, private document uploads, prescription reminders, and Firebase push notifications.
- **Privacy Requests & Admin Operations:** Export/correction/deletion requests with optional user-provided **description** visible in both Mobile and the Admin Portal, doctor verification review, and live AI/vitals/alert telemetry (`AIAnalyticsPanel`).

---

## Technology Stack

- **Mobile:** Flutter & Dart (`dio`, `file_picker`, `video_player`, `zego_uikit_prebuilt_call`)
- **Backend:** Python 3.12, FastAPI, SQLAlchemy, Alembic (**30 migrations** through `0030_prescription_reminders`), Pydantic v2, Uvicorn
- **AI / ML / Imaging:** PyTorch (`2.8.0` CPU), TorchXRayVision, MONAI (`1.6.2`), NiBabel (`5.5.0`), scikit-learn, NumPy, ChromaDB, Pillow, Tesseract OCR, OpenAI/Gemini client
- **Admin Web:** React, TypeScript, Vite
- **Database & Storage:** PostgreSQL (Supabase), Supabase Storage (private buckets with signed URLs)
- **Realtime & DevOps:** Redis (optional chat broker), ClamAV (local Docker scanning), Docker Compose, Render, GitHub Actions

---

## Folder Structure

```text
mobile/    Flutter mobile application (Patient & Doctor) and widget tests
backend/   FastAPI modular monolith, AI/ML/safety engines, Alembic migrations, pytest suite
ml/        Datasets, preprocessing notes, training experiments, and evaluation plans
admin/     React + TypeScript admin portal and Vitest suite
deploy/    Supabase storage SQL policies and deployment helpers
docs/      Architecture, API, database, security, AI/ML governance, and setup docs
tests/     Cross-module integration and end-to-end test areas
.github/   GitHub Actions CI/CD workflows
```

---

## Environment Configuration (AI & Experimental Imaging)

### Enable Hybrid LLM (`AI + Rules`)
Set these environment variables on **Render** and/or in `backend/.env`:
```env
AI_FEATURES_ENABLED=true
LLM_API_KEY=<your-api-key>
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_MODEL_NAME=gemini-3.1-flash-lite
```
If `AI_FEATURES_ENABLED=false` or `LLM_API_KEY` is missing/unavailable, Smart Intake and Medication Safety fall back cleanly to deterministic `local_rules`.

### Experimental Imaging Flags (Safe Defaults on Render)
Render staging deploys with `INSTALL_CT_DEPS=false` (fast builds on the 512 MB free tier) and all experimental imaging flags **disabled**:
```env
XRAY_SCREENING_ENABLED=false
XRAY_SCREENING_MODEL_LICENSE_ACKNOWLEDGED=false
XRAY_SCREENING_RETENTION_DAYS=0
CT_SCREENING_ENABLED=false
CT_SCREENING_MODEL_LICENSE_ACKNOWLEDGED=false
CT_SCREENING_RETENTION_DAYS=0
MEDICAL_DOCUMENT_SCAN_ENABLED=false
```
Local `docker-compose.yml` enables `INSTALL_CT_DEPS=true`, mounts `./backend/ct_bundles:/app/ct_bundles:ro`, and runs fail-closed ClamAV scanning.

> **Security Note:** Never commit `.env`, `mobile/dart_defines.json`, API keys, Zego secrets, or release keystores to version control.

---

## Local Setup & Testing

See [docs/development/local-setup.md](docs/development/local-setup.md) for full environment setup (`.env` files, Supabase, Firebase, and Android setup).

### Run Test Suites

- **Backend + end-to-end:**
  ```bash
  cd backend
  DATABASE_URL="sqlite:///:memory:" .venv/bin/pytest -q tests ../tests/e2e
  ```
- **Backend lint:**
  ```bash
  cd backend
  .venv/bin/ruff check app tests
  ```
- **Mobile (analyzer + tests):**
  ```bash
  cd mobile
  flutter analyze
  flutter test
  ```
- **Admin (tests + production build):**
  ```bash
  cd admin
  npm test -- --run
  npm run build
  ```

---

## Building a Signed Android Release APK

Release signing requires four environment variables (the Gradle build refuses to sign a release APK with the debug key):

```bash
cd mobile
export ANDROID_KEYSTORE_PATH="$HOME/.android/<your-keystore>.jks"
export ANDROID_KEY_ALIAS="<your-alias>"
export ANDROID_KEYSTORE_PASSWORD="<your-keystore-password>"
export ANDROID_KEY_PASSWORD="<your-key-password>"

flutter build apk --release --dart-define-from-file=dart_defines.json
```
Add `--dart-define=XRAY_API_BASE_URL=http://<YOUR_MAC_IP>:8000/api/v1` only when routing X-ray/CT calls to a local Docker stack on the same Wi-Fi.

---

## Documentation & Governance

- [Product Roadmap](docs/roadmap.md) & [Project Progress Scorecard](docs/project-progress.md)
- [Hackathon Demo Story & Rehearsal Guide](docs/hackathon/person-4-integration-demo.md)
- [AI/ML Governance Guide](docs/ai-ml/model-governance.md) & [Dataset Split Instructions](ml/preprocessing/README.md)
- [Experimental Chest X-ray Screening](docs/ai-ml/experimental-chest-xray-screening.md) (research-only; model-weight license review required before enabling)
- [Security Threat Model](docs/security/threat-model.md) & [Abuse Monitoring](docs/security/abuse-monitoring.md)
- [Medical Document Storage](docs/security/medical-document-storage.md) & [Data Lifecycle](docs/security/data-lifecycle.md)
