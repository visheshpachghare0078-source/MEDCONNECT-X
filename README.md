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

    subgraph Backend["FastAPI Modular Monolith (Render)"]
        API["REST & WebSocket API\n(/api/v1)"]
        AUTH["JWT Auth, RBAC & Admin MFA"]
        CHAT["Realtime Chat Broker\n(Redis / In-Memory WS)"]
        AI["AI / NLP / OCR / RAG\n(NLPEngine, LLMClient, ChromaDB)"]
        ML["ML & Deep Learning\n(scikit-learn, PyTorch ANN/LSTM/CNN)"]
        SAFE["Clinical Safety Engine\n(Vitals, Drug-Drug & Allergy Rules)"]
    end

    subgraph Data["Managed Infrastructure"]
        DB["Supabase PostgreSQL\n(23 Tables via Alembic)"]
        ST["Supabase Storage\n(Medical Docs & Profile Photos)"]
        LLM["Gemini / OpenAI-Compatible LLM"]
    end

    M -->|HTTPS / WSS| API
    A -->|HTTPS| API
    API --> AUTH
    API --> CHAT
    API --> AI
    API --> ML
    API --> SAFE
    AI --> LLM
    API --> DB
    API --> ST
```

---

## AI-Assisted Clinical Workflow

```mermaid
sequenceDiagram
    participant P as Patient (Mobile)
    participant API as FastAPI + AI/Safety
    participant D as Doctor (Mobile)
    participant AD as Admin (Web)

    P->>API: Natural language symptoms (EN / HI / MR)
    API-->>P: Structured intake + missing-info prompts
    P->>API: Log vitals (BP, HR, SpO2, Glucose)
    API->>API: Z-score anomaly + range check
    API-->>D: ClinicalAlert + patient timeline
    D->>API: Check drug-drug & allergy safety
    API-->>D: Interaction warnings & acknowledgement flag
    D->>API: Generate & approve Clinical Summary
    API-->>AD: Live aggregate AI & safety telemetry
```

---

## AI, Machine Learning & Deep Learning Capabilities

Clinical AI/ML components are packaged behind explicit service boundaries and are not autonomous diagnoses. The **AI Care Navigator** is limited to non-clinical app help; it does not provide medical advice.

| Domain | Module | Technique / Model | API Endpoint | UI Integration |
|---|---|---|---|---|
| **Multilingual Smart Intake** | `backend/app/ai/nlp_engine.py` | Symptom, severity, duration & allergy extraction across **English, Hindi & Marathi** | `POST /api/v1/ai/smart-intake` | `SmartIntakeModal` (Patient) |
| **Clinical Copilot & LLM** | `backend/app/ai/llm_client.py` | Structured JSON synthesis via Gemini (`gemini-3.1-flash-lite`) / OpenAI-compatible client with heuristic fallback | `POST /api/v1/ai/synthetic-summary`, `/clinical-summaries` | `ClinicalCopilotModal` (Doctor approval) |
| **AI Care Navigator** | `backend/app/ml/care_navigator_intent_classifier.py`, `backend/app/ai/care_navigator.py`, `backend/app/ai/llm_client.py` | Character n-gram TF-IDF + Linear SVM selects a reviewed app-help guide from synthetic examples; low-margin questions use the existing keyword fallback; grounded LLM answers; no patient-record retrieval; attempts to redact common email and phone patterns before provider calls | `POST /api/v1/ai/care-navigator/chat` | Patient dashboard → AI Care Navigator |
| **Medical RAG Search** | `backend/app/ai/rag_engine.py` | **ChromaDB** vector store with chunking and patient-isolated metadata retrieval | `POST /api/v1/rag/knowledge-search` | Backend API |
| **Lab Report OCR** | `backend/app/ai/ocr_engine.py` | Image preprocessing (`PIL` / `numpy`) + clinical lab parser (Hb, Glucose, HbA1c, Platelets, Creatinine, Cholesterol) | `POST /api/v1/ocr/analyze-lab-report` | `LabReportOcrModal` (Patient & Doctor) |
| **Experimental Chest X-ray Screening** | `backend/app/services/xray_screening_service.py` | TorchXRayVision DenseNet-121 pretrained research model; not for medical use, never a diagnosis, disabled by default and unavailable in production | `/api/v1/xray-screening/*` | Doctor dashboard → X-ray (requires approved doctor/patient connection; radiologist verification) |
| **Medication Safety** | `backend/app/safety/safety_engine.py` | Drug-drug interaction & allergy cross-reactivity rules | `POST /api/v1/safety/check-medications` | `MedicationSafetyModal` (Patient & Doctor) |
| **Vital Anomaly Detection** | `backend/app/ml/predictive_analytics.py` | Baseline **Z-score** outlier detection (`z > 2.5`) + Framingham/ASCVD cardiovascular risk scoring | `GET /api/v1/patients/{id}/analytics/anomaly-detection` | `VitalsTrackerCard` (Patient) |
| **ML Doctor Ranking** | `backend/app/ml/doctor_discovery_ranker.py` | **TF-IDF character n-grams** (`2–5`) + cosine similarity for spelling-tolerant doctor search | `GET /api/v1/doctors` | Patient Doctor Discovery |
| **Clinical ML Pipeline** | `backend/app/ml/clinical_ml_pipeline.py` | **scikit-learn** supervised (LogReg, RF, GBDT, SVM, DT) & unsupervised (K-Means, DBSCAN, PCA) | `POST /api/v1/ml/train-and-evaluate`, `/ml/cluster-cohort` | Backend API |
| **Deep Learning Risk experiment** | `backend/app/ml/deep_learning_engine.py` | PyTorch architectures have no trained weights and are not valid for risk prediction; endpoints are disabled in staging and production | `POST /api/v1/dl/evaluate-risk-ann`, `/dl/evaluate-vitals-sequence-lstm` | Backend API (disabled) |

---

## Core Platform Features

- **Accounts, RBAC & Security:** JWT authentication with token revocation, role-based access (`patient`, `doctor`, `admin`), admin TOTP MFA, rate limiting, and append-only audit logging.
- **Verified Doctor Discovery:** Credential verification workflow (`pending` / `approved` / `rejected`), specialty quick-filters, profile modal (`DoctorProfileModal`), and recurring weekly availability slots.
- **Care Connections & Appointments:** Patient-doctor connection requests, slot-based booking, upcoming appointment banner, reschedule proposals, and cancellation reasons.
- **Real-Time Care Communication:** Authenticated WebSocket chat with Redis pub/sub broker (`RedisChatBroker` / `InMemoryChatBroker`), typing indicators, read/delivered receipts, and ZegoCloud video consultations.
- **Medical Records & Prescriptions:** Structured health timeline, private document uploads, prescription tracking, and push notifications via Firebase.
- **Admin Operations & Telemetry:** Live operations queue, doctor verification review, privacy request fulfillment (export/correction/deletion), and live AI/vitals/alert telemetry (`AIAnalyticsPanel`).

---

## Technology Stack

- **Mobile:** Flutter & Dart (`dio`, `file_picker`, `video_player`, `zego_uikit_prebuilt_call`)
- **Backend:** Python 3.12, FastAPI, SQLAlchemy, Alembic, Pydantic v2, Uvicorn
- **AI / ML:** PyTorch, scikit-learn, NumPy, ChromaDB, Pillow, OpenAI/Gemini client
- **Admin Web:** React, TypeScript, Vite
- **Database & Storage:** PostgreSQL (Supabase), Supabase Storage
- **Realtime & DevOps:** Redis (optional chat broker), Docker, Render, GitHub Actions

---

## Folder Structure

```text
mobile/    Flutter mobile application (Patient & Doctor) and widget tests
backend/   FastAPI modular monolith, AI/ML/safety engines, Alembic migrations, pytest suite
ml/        Datasets, preprocessing notes, training experiments, and evaluation plans
admin/     React + TypeScript admin portal and Vitest suite
docs/      Architecture, API, database, security, AI/ML governance, and setup docs
tests/     Cross-module integration and end-to-end test areas
.github/   GitHub Actions CI/CD workflows
```

---

## Local Setup & Testing

See [docs/development/local-setup.md](docs/development/local-setup.md) for full environment setup (`.env` files, Supabase, Firebase, and Android setup).

### Run Test Suites

- **Backend + end-to-end (`108` tests):**
  ```bash
  cd backend
  DATABASE_URL="sqlite:///:memory:" .venv/bin/pytest -q tests ../tests/e2e
  ```
- **Mobile (`39` tests + analyzer):**
  ```bash
  cd mobile
  flutter analyze
  flutter test
  ```
- **Admin (`3` tests + production build):**
  ```bash
  cd admin
  npm test -- --run
  npm run build
  ```

---

## Documentation & Governance

- [Product Roadmap](docs/roadmap.md) & [Project Progress Scorecard](docs/project-progress.md)
- [Hackathon Demo Story & Rehearsal Guide](docs/hackathon/person-4-integration-demo.md)
- [AI/ML Governance Guide](docs/ai-ml/model-governance.md) & [Dataset Split Instructions](ml/preprocessing/README.md)
- [Experimental Chest X-ray Screening](docs/ai-ml/experimental-chest-xray-screening.md) (research-only; model-weight license review required before enabling)
- [Security Threat Model](docs/security/threat-model.md) & [Abuse Monitoring](docs/security/abuse-monitoring.md)
- [Medical Document Storage](docs/security/medical-document-storage.md) & [Data Lifecycle](docs/security/data-lifecycle.md)
