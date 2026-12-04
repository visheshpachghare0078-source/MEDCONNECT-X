# MEDCONNECT X — Team Onboarding Guide

Welcome to **MEDCONNECT X**. This guide covers local setup, secret hygiene, verification commands, Git workflow, and our four-person work split.

---

## 1. Clone & Local Setup

1. **Clone the repository**
   ```sh
   git clone https://github.com/visheshpachghare0078-source/MEDCONNECT-X.git
   cd MEDCONNECT-X
   ```

2. **Copy `.env.example` templates (never commit `.env` files)**
   - Root (for Docker Compose): `cp .env.example .env`
   - Backend: `cp backend/.env.example backend/.env`
   - Admin: `cp admin/.env.example admin/.env`
   - Mobile: `cp mobile/.env.example mobile/.env`

   > **Secrets Policy:** Never commit `.env` files, `backend/secrets/`, database URLs, API keys, or demo passwords. Obtain any shared staging/LLM/Firebase/Supabase secrets from the team lead over a **secure channel** (e.g., encrypted password manager or 1:1 secure share), not in Git, issues, or screenshots.

3. **Backend (FastAPI)**
   ```sh
   cd backend
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt -r requirements-dev.txt
   alembic upgrade head
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
   - See [docs/development/local-setup.md](development/local-setup.md) for Docker Compose (`docker-compose.yml`), ClamAV malware-scanner profiles, and Firebase Admin setup (`backend/secrets/firebase-service-account.json`).

4. **Mobile App (Flutter on Android)**
   ```sh
   cd mobile
   flutter pub get
   ```
   - **Android Emulator** (defaults to `10.0.2.2:8000`):
     ```sh
     flutter run -d emulator-5554 --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1
     ```
   - **Physical Android Device** (same Wi-Fi as your Mac):
     Find your Mac's LAN IP (`ipconfig getifaddr en0`) and pass it at runtime:
     ```sh
     flutter run --dart-define=API_BASE_URL=http://<MAC_LAN_IP>:8000/api/v1
     ```
   - Never hardcode a personal LAN IP into committed Dart files. Deployed/release builds automatically target HTTPS staging.

5. **Admin Portal (React + Vite)**
   ```sh
   cd admin
   npm ci
   npm run dev
   ```

---

## 2. Verification Commands

Run the relevant checks before opening a pull request:

- **Backend:**
  ```sh
  cd backend && DATABASE_URL="sqlite:///:memory:" .venv/bin/pytest -q
  ```
- **Mobile:**
  ```sh
  cd mobile && flutter analyze && flutter test
  ```
- **Admin:**
  ```sh
  cd admin && npm test -- --run && npm run build
  ```

---

## 3. Branch & Pull-Request Workflow

- Keep `main` always green and deployable—**never push directly to `main`**.
- Create a short-lived feature branch per task:
  ```sh
  git checkout main && git pull origin main
  git checkout -b feat/<area>-<short-description>
  ```
- Keep PRs small, focused, and paired with tests (`pytest`, `flutter test`, or `vitest`).
- Require at least **one teammate review** before merging, and verify CI passes before squashing/merging.
- Never commit `.env`, `*.db`, `*.apk`, `backend/secrets/`, or `build/` artifacts.

---

## 4. Team Work Split (4-Person Ownership)

| Track | Owner Role | Primary Directories | Key Responsibilities |
|---|---|---|---|
| **A. Patient Mobile App** | Patient Experience | `mobile/lib/features/patient/`, `mobile/lib/features/appointments/`, `mobile/lib/features/chat/` | Doctor discovery & profile modal, slot booking/reschedule/cancel, vitals tracker, smart intake, lab OCR, medication safety UI, real-time chat |
| **B. Doctor Mobile App** | Clinician Experience | `mobile/lib/features/doctor/`, `mobile/lib/features/records/`, `mobile/lib/features/prescriptions/` | Doctor availability & verification flow, patient queue, Clinical Copilot (draft & sign-off), timelines, prescriptions, video consultations |
| **C. FastAPI Backend & DB Integration** | Platform & Data | `backend/app/api/`, `backend/app/services/`, `backend/app/models/`, `backend/migrations/`, `admin/` | Auth/JWT/RBAC, Alembic migrations, Supabase PostgreSQL & Storage integration, WebSocket chat broker, readiness/health checks, Admin portal |
| **D. AI/ML Features, Safeguards & Demo Evaluation** | Clinical AI & Safety | `backend/app/ai/`, `backend/app/ml/`, `backend/app/safety/`, `ml/` | Multilingual NLP intake, LLM/RAG/OCR pipelines, scikit-learn & PyTorch risk models, drug/allergy safety rules, synthetic demo datasets & evaluation |

---

## 5. Integration Expectations

- **Contract-first changes:** Any backend schema or route change must update Pydantic schemas, backend tests, and the matching Flutter repository/model or Admin API client in the same PR (or coordinated PRs).
- **Clinician-in-the-loop AI:** All AI/ML outputs are decision-support only—keep safety notices and explicit doctor approval gates intact, and test with synthetic data only.
- **No secret leakage:** Never place real patient data, keys, tokens, or passwords in code, tests, screenshots, or docs.

---

## 6. Shared End-to-End Demo Rehearsal Checklist

Run this checklist together before any live demo:

1. **API Health & Readiness:** Confirm `/api/v1/health` and `/api/v1/ready` return `HTTP 200` (wake free-tier hosting 30s beforehand if needed).
2. **Patient Flow (Physical Android Device):**
   - Sign in with a synthetic patient test account (credentials shared privately).
   - Run **AI Smart Intake** (English/Hindi/Marathi) → verify structured extraction.
   - Log a vital reading in **Vitals Tracker** → verify range/anomaly check.
   - Test **Medication Safety** (`POST /safety/check-medications`) and **Lab Report OCR**.
   - Browse verified doctors, book/reschedule/cancel a slot, and send a real-time chat message.
3. **Doctor Flow (Second Device / Account):**
   - Sign in as a verified synthetic doctor account.
   - Accept/manage appointment, open **AI Copilot**, synthesize a summary, and complete **Clinically Approve & Sign**.
4. **Admin Portal:**
   - Open Admin Web UI → verify **Operations** queue and **AI & Clinical Intelligence Telemetry** reflect live database counts.
5. **Clean State Check:** Confirm `git status` on the demo branch is clean and no temporary test artifacts or secrets were committed.
