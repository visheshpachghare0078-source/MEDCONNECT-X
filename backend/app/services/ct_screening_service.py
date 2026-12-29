"""Research-only MONAI CT screening and radiologist verification workflows."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
import gzip
import io
import logging
from pathlib import Path
from uuid import uuid4

from PIL import Image, UnidentifiedImageError
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.models.care_connection import CareConnection
from app.models.ct_study import CtStudy
from app.models.doctor_verification import DoctorVerification
from app.models.medical_record import MedicalRecord
from app.models.user import User
from app.schemas.ct_screening import (
    CtFileLinkResponse,
    CtReviewRequest,
    CtStudyResponse,
)
from app.services.audit_service import AuditService
from app.services.errors import (
    ConflictError,
    CtModelUnavailableError,
    CtScreeningDisabledError,
    InvalidCtVolumeError,
    MedicalDocumentStorageError,
    ResourceNotFoundError,
)
from app.services.medical_document_scanner import MedicalDocumentScanner
from app.services.medical_document_storage import MedicalDocumentStorage

logger = logging.getLogger(__name__)
_MODEL_NAME = "MONAI 3D CT Bundle (CPU research inference)"
_ALLOWED_BODY_REGIONS = {"chest", "head", "abdomen", "pelvis", "spine", "other"}
_MODEL_OUTPUT_THRESHOLD = 0.5


class CtScreeningService:
    @classmethod
    def create_study(
        cls,
        doctor: User,
        *,
        patient_id: str,
        filename: str,
        content_type: str | None,
        content: bytes,
        body_region: str = "chest",
    ) -> CtStudyResponse:
        cls._ensure_enabled()
        region = body_region.strip().lower() or "chest"
        if region not in _ALLOWED_BODY_REGIONS:
            raise InvalidCtVolumeError(
                f"Unsupported body region. Choose one of: {', '.join(sorted(_ALLOWED_BODY_REGIONS))}."
            )
        if not content or len(content) > settings.ct_screening_max_bytes:
            raise InvalidCtVolumeError(
                "The CT file is empty or exceeds the configured size limit."
            )

        safe_name = Path(filename or "ct-study").name[:255]
        normalized_type, extension, quality_warning = cls._validate_file(
            safe_name, content_type, content
        )

        init_db()
        with SessionLocal() as session:
            if doctor.role == "patient":
                if patient_id != doctor.id:
                    raise ResourceNotFoundError("Patient not found.")
            else:
                patient = session.get(User, patient_id)
                connection = session.scalars(
                    select(CareConnection).where(
                        CareConnection.patient_id == patient_id,
                        CareConnection.doctor_id == doctor.id,
                        CareConnection.status == "accepted",
                    )
                ).first()
                if (
                    patient is None
                    or patient.role != "patient"
                    or connection is None
                    or not cls._is_approved_doctor(session, doctor.id)
                ):
                    raise ResourceNotFoundError("Connected patient not found.")

        MedicalDocumentScanner.scan(content)
        study_id = str(uuid4())
        storage_key = f"ct/{study_id}{extension}"
        MedicalDocumentStorage.upload(
            storage_key=storage_key,
            content=content,
            content_type=normalized_type,
        )
        try:
            now = datetime.now(timezone.utc)
            try:
                if extension not in {".nii", ".nii.gz"}:
                    outputs = None
                    analysis_status = "skipped_2d"
                else:
                    outputs = cls._infer(content, extension=extension, body_region=region)
                    analysis_status = "completed"
            except CtModelUnavailableError as exc:
                outputs = None
                analysis_status = "failed"
                note = str(exc)
                if not quality_warning:
                    quality_warning = note
                elif note not in quality_warning and "2D key-slice" not in quality_warning:
                    quality_warning = f"{quality_warning} {note}".strip()
            analyzed_at = datetime.now(timezone.utc)
            study = CtStudy(
                id=study_id,
                patient_id=patient_id,
                uploaded_by_user_id=doctor.id,
                file_storage_key=storage_key,
                content_type=normalized_type,
                filename=safe_name,
                body_region=region,
                size_bytes=len(content),
                model_name=_MODEL_NAME,
                model_outputs=outputs,
                analysis_status=analysis_status,
                quality_warning=quality_warning,
                expires_at=now + timedelta(days=settings.ct_screening_retention_days),
                analyzed_at=analyzed_at,
                created_at=now,
            )
            with SessionLocal() as session:
                session.add(study)
                AuditService.record(
                    session,
                    actor_user_id=doctor.id,
                    action="ct_screening.created",
                    resource_type="ct_study",
                    resource_id=study.id,
                )
                session.commit()
                session.refresh(study)
                return cls._response(study)
        except Exception:
            try:
                MedicalDocumentStorage.remove(storage_key=storage_key)
            except MedicalDocumentStorageError:
                logger.warning("Could not roll back CT storage object after DB failure.")
            raise

    @classmethod
    def list_studies(
        cls,
        actor: User,
        *,
        patient_id: str | None = None,
        limit: int = 50,
    ) -> list[CtStudyResponse]:
        cls._ensure_enabled()
        init_db()
        with SessionLocal() as session:
            target_patient_id = actor.id if actor.role == "patient" else patient_id
            if not target_patient_id:
                raise ResourceNotFoundError("Patient not found.")
            cls._authorize_patient(session, actor, target_patient_id)
            now = datetime.now(timezone.utc)
            rows = session.scalars(
                select(CtStudy)
                .where(
                    CtStudy.patient_id == target_patient_id,
                    or_(CtStudy.expires_at.is_(None), CtStudy.expires_at > now),
                )
                .order_by(CtStudy.created_at.desc())
                .limit(limit)
            ).all()
            return [cls._response(row) for row in rows]

    @classmethod
    def get_study(cls, actor: User, study_id: str) -> CtStudyResponse:
        cls._ensure_enabled()
        init_db()
        with SessionLocal() as session:
            study = cls._authorized_study(session, actor, study_id)
            return cls._response(study)

    @classmethod
    def create_file_link(cls, actor: User, study_id: str) -> CtFileLinkResponse:
        cls._ensure_enabled()
        init_db()
        with SessionLocal() as session:
            study = cls._authorized_study(session, actor, study_id)
            ttl = settings.medical_document_signed_url_ttl_seconds
            url = MedicalDocumentStorage.create_download_url(
                storage_key=study.file_storage_key,
                expires_in_seconds=ttl,
            )
            expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl)
            AuditService.record(
                session,
                actor_user_id=actor.id,
                action="ct_screening.file_link_created",
                resource_type="ct_study",
                resource_id=study.id,
            )
            session.commit()
            return CtFileLinkResponse(url=url, expires_at=expires_at)

    @classmethod
    def review_study(
        cls,
        doctor: User,
        study_id: str,
        payload: CtReviewRequest,
    ) -> CtStudyResponse:
        cls._ensure_enabled()
        init_db()
        with SessionLocal() as session:
            if not cls._is_approved_radiologist(session, doctor.id):
                raise ResourceNotFoundError("Approved radiologist credential required.")
            study = cls._authorized_study(session, doctor, study_id, for_update=True)
            if study.verified_at is not None:
                raise ConflictError("This CT study has already been verified by a radiologist.")
            verified_findings = [item.strip() for item in payload.verified_findings if item.strip()]
            now = datetime.now(timezone.utc)
            report_notes = [
                f"CT Region: {study.body_region}",
                f"Source file: {study.filename}",
                f"Verified findings: {', '.join(verified_findings) if verified_findings else 'None listed'}",
                f"Interpretation: {payload.interpretation.strip()}",
            ]
            if payload.comments and payload.comments.strip():
                report_notes.append(f"Comments: {payload.comments.strip()}")
            report = MedicalRecord(
                id=str(uuid4()),
                patient_id=study.patient_id,
                title=f"Verified CT Report ({study.body_region.title()})",
                category="imaging",
                recorded_on=now.date(),
                notes="\n\n".join(report_notes),
            )
            session.add(report)
            session.flush()
            study.radiologist_id = doctor.id
            study.verified_findings = verified_findings
            study.radiologist_interpretation = payload.interpretation.strip()
            study.radiologist_comments = payload.comments.strip() if payload.comments else None
            study.verified_at = now
            study.final_report_id = report.id
            AuditService.record(
                session,
                actor_user_id=doctor.id,
                action="ct_screening.radiologist_verified",
                resource_type="ct_study",
                resource_id=study.id,
            )
            session.commit()
            session.refresh(study)
            return cls._response(study)

    @staticmethod
    def _ensure_enabled() -> None:
        if settings.environment.lower() == "production":
            raise CtScreeningDisabledError(
                "Experimental CT screening is unavailable in production."
            )
        if not settings.ct_screening_enabled:
            raise CtScreeningDisabledError(
                "Experimental CT screening is disabled on this server."
            )
        if not settings.ct_screening_model_license_acknowledged:
            raise CtScreeningDisabledError(
                "Review and acknowledge the CT model-weight terms before enabling CT screening."
            )
        if settings.ct_screening_retention_days <= 0:
            raise CtScreeningDisabledError(
                "Configure a reviewed positive CT retention period before enabling screening."
            )

    @staticmethod
    def _validate_file(
        filename: str, content_type: str | None, content: bytes
    ) -> tuple[str, str, str | None]:
        lower = filename.lower()
        normalized_type = (content_type or "").lower().strip()
        if lower.endswith(".nii.gz"):
            if not content.startswith(b"\x1f\x8b"):
                raise InvalidCtVolumeError("Invalid gzip header for NIfTI (.nii.gz) volume.")
            try:
                with gzip.GzipFile(fileobj=io.BytesIO(content)) as gz:
                    header = gz.read(348)
            except OSError as exc:
                raise InvalidCtVolumeError("Could not decompress .nii.gz CT volume.") from exc
            if len(header) < 348:
                raise InvalidCtVolumeError("NIfTI header is truncated or invalid.")
            return "application/gzip", ".nii.gz", None

        if lower.endswith(".nii"):
            if len(content) < 348:
                raise InvalidCtVolumeError("NIfTI header is truncated or invalid.")
            return "application/octet-stream", ".nii", None

        if normalized_type in {"image/jpeg", "image/jpg"} or lower.endswith((".jpg", ".jpeg")):
            if not content.startswith(b"\xff\xd8\xff"):
                raise InvalidCtVolumeError("File content does not match JPEG format.")
            CtScreeningService._validate_2d_image(content, "JPEG")
            return (
                "image/jpeg",
                ".jpg",
                "2D key-slice image uploaded; full 3D MONAI inference requires a NIfTI (.nii/.nii.gz) CT volume.",
            )

        if normalized_type == "image/png" or lower.endswith(".png"):
            if not content.startswith(b"\x89PNG\r\n\x1a\n"):
                raise InvalidCtVolumeError("File content does not match PNG format.")
            CtScreeningService._validate_2d_image(content, "PNG")
            return (
                "image/png",
                ".png",
                "2D key-slice image uploaded; full 3D MONAI inference requires a NIfTI (.nii/.nii.gz) CT volume.",
            )

        raise InvalidCtVolumeError(
            "Unsupported CT file format. Upload a NIfTI (.nii / .nii.gz) volume or a JPEG/PNG key slice."
        )

    @staticmethod
    def _validate_2d_image(content: bytes, expected_format: str) -> None:
        try:
            with Image.open(io.BytesIO(content)) as img:
                if img.format != expected_format:
                    raise InvalidCtVolumeError("Image format does not match declared file type.")
                if img.width < 128 or img.height < 128:
                    raise InvalidCtVolumeError("Image resolution is too small to review.")
                img.load()
        except InvalidCtVolumeError:
            raise
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise InvalidCtVolumeError("The CT image is corrupted or cannot be decoded.") from exc

    @staticmethod
    def _infer(
        content: bytes,
        *,
        extension: str,
        body_region: str,
    ) -> list[dict[str, object]]:
        """Run real MONAI 3D bundle inference when installed and configured.

        Never fabricates mock predictions or placeholder scores.
        """
        if extension not in {".nii", ".nii.gz"}:
            raise CtModelUnavailableError(
                "3D MONAI CT inference requires a NIfTI (.nii/.nii.gz) volume. "
                "The 2D key slice is stored safely for radiologist review."
            )
        bundle_path = settings.ct_screening_model_bundle_path
        if not bundle_path:
            raise CtModelUnavailableError(
                "No licensed MONAI CT model bundle path (CT_SCREENING_MODEL_BUNDLE_PATH) is configured."
            )
        try:
            import monai  # noqa: F401
            import nibabel as nib  # noqa: F401
            import torch
        except Exception as exc:
            raise CtModelUnavailableError(
                "MONAI/nibabel runtime dependencies are not installed in this container."
            ) from exc

        loaded = _load_monai_bundle(bundle_path)
        mode, runner, labels = loaded
        try:
            import tempfile

            with tempfile.NamedTemporaryFile(suffix=extension, delete=True) as tmp:
                tmp.write(content)
                tmp.flush()
                if mode == "retinanet_detector":
                    from monai.transforms import (
                        Compose,
                        EnsureChannelFirstd,
                        EnsureTyped,
                        LoadImaged,
                        Orientationd,
                        ScaleIntensityRanged,
                    )

                    transforms = Compose(
                        [
                            LoadImaged(keys="image"),
                            EnsureChannelFirstd(keys="image"),
                            Orientationd(keys="image", axcodes="RAS"),
                            ScaleIntensityRanged(
                                keys="image",
                                a_min=-1024.0,
                                a_max=300.0,
                                b_min=0.0,
                                b_max=1.0,
                                clip=True,
                            ),
                            EnsureTyped(keys="image"),
                        ]
                    )
                    item = transforms({"image": tmp.name})
                    image_tensor = item["image"].unsqueeze(0).to(torch.device("cpu"))
                    with torch.no_grad():
                        preds = runner(image_tensor, use_inferer=True)
                    pred = preds[0] if isinstance(preds, list) and preds else {}
                    scores_raw = pred.get("label_scores")
                    scores = (
                        scores_raw.detach().cpu().flatten().tolist()
                        if hasattr(scores_raw, "detach")
                        else []
                    )
                    outputs: list[dict[str, object]] = []
                    for idx, score in enumerate(sorted(scores, reverse=True)[:10]):
                        score_val = float(max(0.0, min(1.0, score)))
                        outputs.append(
                            {
                                "label": f"Lung Nodule (candidate #{idx + 1})",
                                "score": score_val,
                                "flagged": score_val >= _MODEL_OUTPUT_THRESHOLD,
                            }
                        )
                    return outputs

                # Generic MONAI classification bundle fallback
                import nibabel as nib

                img = nib.load(tmp.name)
                data = img.get_fdata(dtype="float32")
                tensor = torch.from_numpy(data)
                while tensor.ndim < 5:
                    tensor = tensor.unsqueeze(0)
                with torch.no_grad():
                    logits = runner(tensor.to(torch.device("cpu")))
                    probs = torch.sigmoid(logits).flatten().tolist()
                outputs = []
                for idx, score in enumerate(probs):
                    label = labels[idx] if idx < len(labels) else f"{body_region}_finding_{idx + 1}"
                    score_val = float(score)
                    outputs.append(
                        {
                            "label": label,
                            "score": score_val,
                            "flagged": score_val >= _MODEL_OUTPUT_THRESHOLD,
                        }
                    )
                return outputs
        except CtModelUnavailableError:
            raise
        except Exception as exc:
            logger.exception("MONAI CT model inference failed.")
            raise CtModelUnavailableError(
                "The configured MONAI CT model could not process this volume."
            ) from exc

    @classmethod
    def _authorized_study(
        cls,
        session: Session,
        actor: User,
        study_id: str,
        *,
        for_update: bool = False,
    ) -> CtStudy:
        study = (
            session.scalars(
                select(CtStudy).where(CtStudy.id == study_id).with_for_update()
            ).first()
            if for_update
            else session.get(CtStudy, study_id)
        )
        if study is None or cls._is_expired(study.expires_at):
            raise ResourceNotFoundError("CT study not found.")
        cls._authorize_patient(session, actor, study.patient_id)
        return study

    @staticmethod
    def _is_expired(expires_at: datetime | None) -> bool:
        if expires_at is None:
            return False
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        return expires_at <= datetime.now(timezone.utc)

    @staticmethod
    def _authorize_patient(session: Session, actor: User, patient_id: str) -> None:
        if actor.role == "patient" and actor.id == patient_id:
            return
        if actor.role == "doctor":
            connection = session.scalars(
                select(CareConnection).where(
                    CareConnection.patient_id == patient_id,
                    CareConnection.doctor_id == actor.id,
                    CareConnection.status == "accepted",
                )
            ).first()
            if connection is not None:
                return
        raise ResourceNotFoundError("CT study not found.")

    @staticmethod
    def _is_approved_radiologist(session: Session, doctor_id: str) -> bool:
        verification = session.scalars(
            select(DoctorVerification)
            .where(
                DoctorVerification.doctor_id == doctor_id,
                DoctorVerification.status == "approved",
            )
            .order_by(DoctorVerification.submitted_at.desc())
        ).first()
        return bool(verification and "radiolog" in verification.specialty.casefold())

    @staticmethod
    def _is_approved_doctor(session: Session, doctor_id: str) -> bool:
        return (
            session.scalars(
                select(DoctorVerification.id).where(
                    DoctorVerification.doctor_id == doctor_id,
                    DoctorVerification.status == "approved",
                )
            ).first()
            is not None
        )

    @staticmethod
    def _response(study: CtStudy) -> CtStudyResponse:
        if study.analysis_status == "skipped_2d":
            analysis_status = "2D Slice (No 3D AI)"
        elif study.analysis_status == "failed":
            analysis_status = "AI Analysis Failed"
        else:
            analysis_status = "AI Analysis Completed"
        review_status = (
            "Reviewed by Radiologist"
            if study.verified_at is not None
            else "Awaiting Radiologist Review"
        )
        status = (
            review_status
            if study.verified_at is not None
            else analysis_status
            if study.analysis_status == "failed"
            else review_status
        )
        return CtStudyResponse(
            id=study.id,
            patient_id=study.patient_id,
            uploaded_by_user_id=study.uploaded_by_user_id,
            content_type=study.content_type,
            filename=study.filename,
            body_region=study.body_region,
            size_bytes=study.size_bytes,
            model_name=study.model_name,
            model_outputs=study.model_outputs,
            analysis_status=analysis_status,
            review_status=review_status,
            status=status,
            quality_warning=study.quality_warning,
            radiologist_id=study.radiologist_id,
            verified_findings=study.verified_findings,
            radiologist_interpretation=study.radiologist_interpretation,
            radiologist_comments=study.radiologist_comments,
            verified_at=study.verified_at,
            final_report_id=study.final_report_id,
            analyzed_at=study.analyzed_at,
            created_at=study.created_at,
        )


@lru_cache(maxsize=1)
def _load_monai_bundle(bundle_path: str):
    """Load an operator-provided licensed MONAI bundle on CPU; never fabricate outputs."""
    path = Path(bundle_path)
    if not path.exists():
        raise CtModelUnavailableError(f"MONAI CT bundle path does not exist: {bundle_path}")
    try:
        import json
        import torch
        from monai.bundle import ConfigParser

        meta_path = path / "configs" / "metadata.json"
        labels: list[str] = []
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            outputs_meta = meta.get("network_data_format", {}).get("outputs", {})
            for spec in outputs_meta.values():
                if isinstance(spec, dict) and isinstance(spec.get("channel_def"), dict):
                    labels = [str(v) for v in spec["channel_def"].values()]
                    break

        inference_cfg = json.loads((path / "configs" / "inference.json").read_text(encoding="utf-8"))
        parser = ConfigParser()
        parser.read_config(str(path / "configs" / "inference.json"))
        parser.parse()
        network = parser.get_parsed_content("network_def")
        weights_file = path / "models" / "model.pt"
        state = torch.load(str(weights_file), map_location="cpu", weights_only=True)
        network.load_state_dict(state)
        network.eval()
        network = network.to(torch.device("cpu"))

        if "detector" in inference_cfg:
            from monai.apps.detection.networks.retinanet_detector import RetinaNetDetector

            anchor_generator = parser.get_parsed_content("anchor_generator")
            detector = RetinaNetDetector(
                network=network,
                anchor_generator=anchor_generator,
                debug=False,
                spatial_dims=int(inference_cfg.get("spatial_dims", 3)),
                num_classes=int(inference_cfg.get("num_classes", 1)),
                size_divisible=inference_cfg.get("size_divisible", [16, 16, 8]),
            )
            detector.set_target_keys(box_key="box", label_key="label")
            detector.set_box_selector_parameters(
                score_thresh=0.02,
                topk_candidates_per_level=1000,
                nms_thresh=0.22,
                detections_per_img=300,
            )
            detector.set_sliding_window_inferer(
                roi_size=[128, 128, 64],
                overlap=0.25,
                sw_batch_size=1,
                mode="constant",
                device="cpu",
            )
            detector.eval()
            return "retinanet_detector", detector, labels

        return "classifier", network, labels
    except Exception as exc:
        logger.exception("Could not load configured MONAI CT bundle.")
        raise CtModelUnavailableError(
            "The configured MONAI CT model bundle could not be loaded."
        ) from exc
