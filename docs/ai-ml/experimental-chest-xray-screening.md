# Experimental chest X-ray screening

## Safety and scope

This is an experimental hackathon/research prototype, **not for medical use**.
The upstream TorchXRayVision project says its models are for research and
software development, not diagnosis or clinical decision-making. Do not use
this feature to make patient-care decisions, diagnose, rule out disease, or
prioritize emergencies. A qualified radiologist must review the original image
and author the final interpretation. There is no clinical validation claim for
MEDCONNECT-X.

The X-ray feature is off by default and rejected whenever `ENVIRONMENT` is
`production`. The app currently has no radiology-technician role: upload is
limited to an approved doctor with an accepted patient connection, and final
verification is limited to a doctor whose approved specialty includes
"radiology". Only JPEG/PNG are accepted; DICOM, view identification, and
clinical image-quality guarantees are out of scope.

Use only authorized, appropriately licensed, de-identified sample images for
development demonstrations. The basic blank/contrast/edge checks only catch
some unsuitable files; they do not prove that the image is a chest X-ray or
that model results are reliable.

## Model, outputs, and licensing

The backend uses TorchXRayVision `DenseNet(weights="densenet121-res224-all")`,
with the upstream center-crop/224-pixel resize and normalization pipeline. It
does not train or fabricate predictions. The model exposes its supported
labels and scores; the UI presents those as experimental model outputs, never
as probabilities or clinical certainty. Its `0.5` operating-point output
boundary is used only to mark an experimental "flagged" result. It is not a
clinical threshold. A score without a flag is not evidence that a finding is
absent, and the UI always requires independent radiologist review.

The TorchXRayVision software repository is Apache-2.0 licensed and its
documentation says "NOT FOR MEDICAL USE." The checked upstream materials do
not make a separate license for the selected pretrained weight file clear;
its training data spans datasets with distinct terms. Therefore, the weight
license/redistribution rights have **not** been verified here. Before enabling
inference, the operator must separately review the weight and source-dataset
terms for the intended use. Setting
`XRAY_SCREENING_MODEL_LICENSE_ACKNOWLEDGED=true` is only an explicit local
operator gate; it grants no rights and is not a legal review.

Upstream references:

- [TorchXRayVision README and model usage](https://github.com/mlmed/torchxrayvision)
- [TorchXRayVision documentation](https://mlmed.org/torchxrayvision/)
- [TorchXRayVision license](https://github.com/mlmed/torchxrayvision/blob/master/LICENSE)

## Architecture and access control

- FastAPI accepts a doctor upload only for an existing patient with an accepted
  care connection and an approved doctor credential.
- Server-side checks enforce JPEG/PNG content signatures, decoded image format,
  dimensions, size limits, and fail-closed ClamAV scanning.
- Original images are stored in the existing private Supabase medical-document
  bucket with server-only service credentials. Responses never expose the
  storage key. Authorized users receive a short-lived signed image URL; it is
  not a public bucket URL. Set a reviewed positive
  `XRAY_SCREENING_RETENTION_DAYS`; the existing bounded
  `purge-expired-medical-documents` CLI removes expired X-ray objects and their
  study rows too, retaining failed removals for retry.
- Inference runs on CPU. Model load/inference errors persist an
  `AI Analysis Failed` study with no output scores; no fallback or fake result
  is returned. Model weights may need to be fetched/cached the first time.
- Only a currently connected doctor or the patient can retrieve study
  metadata/image links. A radiologist must have an approved radiology specialty,
  and an accepted patient connection to save an independent review, including
  when the AI analysis failed.
- Radiologist verification stores the confirmed/modified finding list,
  interpretation, comments, verifier and timestamp. It also creates a
  `medical_records` imaging entry; `final_report_id` references that final
  report. Model output alone never creates a final report.
- `xray_studies` and its indexes are created by Alembic revision
  `0027_xray_screening`.

The API displays two distinct status dimensions: analysis (`AI Analysis
Completed` or `AI Analysis Failed`) and review (`Awaiting Radiologist Review` or
`Reviewed by Radiologist`). The top-level `status` is `AI Analysis Failed`
unless analysis succeeded, then it follows the radiologist-review state.

## API

All routes are under `/api/v1` and require a bearer token.

| Method and path | Access | Purpose |
|---|---|---|
| `POST /xray-screening/studies` | Approved connected doctor | Multipart `patient_id` and `file`; validate, scan, store, infer, and create study |
| `GET /xray-screening/studies?patient_id=...` | Patient (own studies) or connected doctor | List previous analyses; patient ID defaults to the caller for patient accounts |
| `GET /xray-screening/studies/{study_id}` | Patient owner or connected doctor | Retrieve analysis/review metadata |
| `POST /xray-screening/studies/{study_id}/image-link` | Patient owner or connected doctor | Create a short-lived private signed image URL |
| `POST /xray-screening/studies/{study_id}/review` | Approved radiologist with patient connection | Save verified findings, independent interpretation, and optional comments |

The review request uses `verified_findings` (a list, which may be empty),
`interpretation` (required), and optional `comments`. The response contains a
`final_report_id` only after successful radiologist verification. `created_at`
records when the study was stored, while `analyzed_at` records when the model
attempt finished, including failed attempts. Rate limits apply to upload and
image-link creation.

## Render staging prerequisites

`render.yaml` declares safe disabled defaults for `medconnect-x-staging-api`
while keeping `ENVIRONMENT=staging`:

- `XRAY_SCREENING_ENABLED=false`
- `XRAY_SCREENING_MODEL_LICENSE_ACKNOWLEDGED=false`
- `XRAY_SCREENING_RETENTION_DAYS=0`
- `MEDICAL_DOCUMENT_SCAN_ENABLED=false`

Do **not** enable X-ray screening on Render until all of the following are
completed outside this repo:

1. **Pretrained-weight license review:** Confirm usage/redistribution terms for
   `densenet121-res224-all` and its underlying datasets before setting
   `XRAY_SCREENING_MODEL_LICENSE_ACKNOWLEDGED=true`.
2. **Real-model smoke test in Python 3.12:** Build and run the Docker image in
   a runtime with enough RAM for CPU PyTorch/TorchXRayVision inference (Render's
   `free` plan is not sufficient for TorchXRayVision weights or ClamAV).
3. **Fail-closed malware scanner:** Render does not provide a default `clamav`
   hostname, and `free` web services cannot run a private ClamAV daemon.
   Configure one of the two supported modes in [medical_document_scanner.py](../../backend/app/services/medical_document_scanner.py):
   - **Private-network TCP (`INSTREAM`):** Deploy a private ClamAV service on
     a paid Render plan and set `MEDICAL_DOCUMENT_SCAN_ENABLED=true`,
     `MEDICAL_DOCUMENT_SCANNER_HOST` (private internal address), and
     `MEDICAL_DOCUMENT_SCANNER_PORT=3310`.
   - **Authenticated HTTPS wrapper:** Host an external HTTPS scanner exposing
     `GET /health` (`204`) and `POST /scan` (`204` clean / `422` malware) and
     set `MEDICAL_DOCUMENT_SCAN_ENABLED=true`, `MEDICAL_DOCUMENT_SCANNER_URL`
     (`https://...`), and `MEDICAL_DOCUMENT_SCANNER_TOKEN`.
4. **Private storage and retention:** Confirm `SUPABASE_URL`,
   `SUPABASE_SERVICE_ROLE_KEY`, and private bucket `MEDICAL_DOCUMENTS_BUCKET`,
   set a reviewed positive `XRAY_SCREENING_RETENTION_DAYS`, and schedule
   `python -m app.cli purge-expired-medical-documents --limit 100`.
5. **Production remains blocked:** `Settings` rejects
   `XRAY_SCREENING_ENABLED=true` whenever `ENVIRONMENT=production`.

## Local setup and demo

The backend image uses Python 3.12 and installs CPU PyTorch/TorchVision in
`backend/Dockerfile`; `torchxrayvision==1.5.7` is pinned in
`backend/requirements.txt`. Model support should be checked in that supported
runtime. A local Python version outside the supported package wheel matrix can
fail to build scientific dependencies and is not a supported validation
environment.

1. Configure private Supabase storage and the fail-closed malware scanner using
   the existing [medical-document storage guide](../security/medical-document-storage.md).
2. Keep `ENVIRONMENT` non-production. Set `XRAY_SCREENING_ENABLED=true` only
   after a local weight-license review and set
   `XRAY_SCREENING_MODEL_LICENSE_ACKNOWLEDGED=true` only after that review.
   Configure a reviewed positive `XRAY_SCREENING_RETENTION_DAYS` value as
   well. The production runtime rejects the feature regardless.
3. Build/run the backend in its Python 3.12 container. The selected model's
   weights must be available to the worker; inference returns a failed status
   if installation or weight loading fails.
4. Sign in as an approved doctor with an accepted patient connection, open the
   doctor's **X-ray** tab, choose a JPEG/PNG, and upload it. Use only a
   de-identified sample image whose use is authorized.
5. Inspect the original image and all model outputs. A radiologist credential
   with an approved specialty containing "radiology" can enter an independent
   interpretation, modify or reject suggested findings, and save the final
   report. Verify its report reference in the study response.

The test suite uses generated synthetic pixel images and stubs the inference
boundary to validate API, access, failure, and report behavior; it does not
validate medical performance or replace a real-weight smoke test. Run:

```sh
cd backend
DATABASE_URL=sqlite:// .venv/bin/python -m pytest tests/test_xray_screening.py -q
```

In this environment the local backend venv is Python 3.15 and lacks compatible
TorchVision/TorchXRayVision wheels; the Docker daemon was unavailable, so a
Python 3.12 container build and real pretrained-weight inference were not
verified. Do not describe the model as successfully installed or smoke-tested
until those steps pass with a correctly licensed sample.

If the pretrained weights cannot be licensed or installed, leave screening
disabled and use the existing private medical-record image upload for
radiologist-only review. Do not populate scores from any substitute, heuristic,
or placeholder. A replacement pretrained model is acceptable only after its
weights, intended use, supported labels, and license are independently checked.
