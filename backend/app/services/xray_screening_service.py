"""Research-only chest X-ray screening and radiologist verification workflows."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
import io
import logging
from uuid import uuid4

import numpy as np
from PIL import Image, ImageFilter, ImageStat, UnidentifiedImageError
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.ai.radiology_screening import (
    _compute_gradcam_overlay_b64,
    _prepare_tensor,
)
from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.models.care_connection import CareConnection
from app.models.doctor_verification import DoctorVerification
from app.models.medical_record import MedicalRecord
from app.models.user import User
from app.models.xray_study import XrayStudy
from app.schemas.xray_screening import (
    XrayHighlightResponse,
    XrayImageLinkResponse,
    XrayReviewRequest,
    XrayStudyResponse,
)
from app.services.audit_service import AuditService
from app.services.errors import (
    ConflictError,
    InvalidXrayImageError,
    MedicalDocumentStorageError,
    ResourceNotFoundError,
    XrayModelUnavailableError,
    XrayScreeningDisabledError,
)
from app.services.medical_document_scanner import MedicalDocumentScanner
from app.services.medical_document_storage import MedicalDocumentStorage

logger = logging.getLogger(__name__)
_MODEL_NAME = "TorchXRayVision DenseNet-121 densenet121-res224-all"
_MODEL_OUTPUT_THRESHOLD = 0.5
_SUPPORTED_IMAGES = {
    "image/jpeg": (b"\xff\xd8\xff", ".jpg"),
    "image/jpg": (b"\xff\xd8\xff", ".jpg"),
    "image/png": (b"\x89PNG\r\n\x1a\n", ".png"),
    "image/webp": (b"RIFF", ".webp"),
}
_PIL_FORMAT_TO_MIME = {
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "WEBP": ("image/webp", ".webp"),
}
_NO_FINDING_LABELS = {"no finding", "nofinding"}


class XrayScreeningService:
    @classmethod
    def create_study(
        cls,
        doctor: User,
        *,
        patient_id: str,
        content_type: str | None,
        content: bytes,
    ) -> XrayStudyResponse:
        cls._ensure_enabled()
        if not content or len(content) > settings.xray_screening_max_bytes:
            raise InvalidXrayImageError("The image is empty or exceeds the configured size limit.")
        normalized_type = (content_type or "").lower().split(";")[0].strip()
        try:
            with Image.open(io.BytesIO(content)) as probe:
                detected_format = (probe.format or "").upper()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise InvalidXrayImageError("The image is corrupted or cannot be decoded.") from exc
        if detected_format not in _PIL_FORMAT_TO_MIME:
            raise InvalidXrayImageError("Only JPEG, PNG, and WEBP chest X-ray images are accepted.")
        if detected_format == "WEBP":
            with Image.open(io.BytesIO(content)) as webp_img:
                png_buf = io.BytesIO()
                webp_img.convert("RGB").save(png_buf, format="PNG")
                content = png_buf.getvalue()
            detected_format = "PNG"
        normalized_type, extension = _PIL_FORMAT_TO_MIME[detected_format]

        quality_warning = cls._validate_image(content)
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
                    or not XrayScreeningService._is_approved_doctor(session, doctor.id)
                ):
                    raise ResourceNotFoundError("Connected patient not found.")

        MedicalDocumentScanner.scan(content)
        study_id = str(uuid4())
        storage_key = f"xray/{study_id}{extension}"
        MedicalDocumentStorage.upload(
            storage_key=storage_key,
            content=content,
            content_type=normalized_type,
        )
        try:
            now = datetime.now(timezone.utc)
            try:
                outputs = cls._infer(content)
                analysis_status = "completed"
            except XrayModelUnavailableError:
                outputs = None
                analysis_status = "failed"
            analyzed_at = datetime.now(timezone.utc)
            study = XrayStudy(
                id=study_id,
                patient_id=patient_id,
                uploaded_by_user_id=doctor.id,
                image_storage_key=storage_key,
                content_type=normalized_type,
                size_bytes=len(content),
                model_name=_MODEL_NAME,
                model_outputs=outputs,
                analysis_status=analysis_status,
                quality_warning=quality_warning,
                expires_at=now + timedelta(days=settings.xray_screening_retention_days),
                analyzed_at=analyzed_at,
                created_at=now,
            )
            with SessionLocal() as session:
                session.add(study)
                AuditService.record(
                    session,
                    actor_user_id=doctor.id,
                    action=f"xray_screening.analysis_{analysis_status}",
                    resource_type="xray_study",
                    resource_id=study.id,
                )
                session.commit()
                session.refresh(study)
                return cls._response(study)
        except Exception:
            try:
                MedicalDocumentStorage.remove(storage_key=storage_key)
            except MedicalDocumentStorageError:
                logger.exception("Could not remove unreferenced X-ray image after persistence failure.")
            raise

    @classmethod
    def list_studies(
        cls,
        actor: User,
        *,
        patient_id: str | None,
        limit: int,
    ) -> list[XrayStudyResponse]:
        cls._ensure_enabled()
        init_db()
        requested_patient_id = patient_id or (actor.id if actor.role == "patient" else None)
        if not requested_patient_id:
            raise ResourceNotFoundError("Patient not found.")
        with SessionLocal() as session:
            cls._authorize_patient(session, actor, requested_patient_id)
            now = datetime.now(timezone.utc)
            studies = session.scalars(
                select(XrayStudy)
                .where(XrayStudy.patient_id == requested_patient_id)
                .where(
                    or_(
                        XrayStudy.expires_at.is_(None),
                        XrayStudy.expires_at > now,
                    )
                )
                .order_by(XrayStudy.created_at.desc(), XrayStudy.id.desc())
                .limit(limit)
            ).all()
            AuditService.record(
                session,
                actor_user_id=actor.id,
                action="xray_screening.collection_read",
                resource_type="xray_study_collection",
                resource_id=requested_patient_id,
            )
            session.commit()
            return [cls._response(study) for study in studies]

    @classmethod
    def get_study(cls, actor: User, study_id: str) -> XrayStudyResponse:
        cls._ensure_enabled()
        init_db()
        with SessionLocal() as session:
            study = cls._authorized_study(session, actor, study_id)
            AuditService.record(
                session,
                actor_user_id=actor.id,
                action="xray_screening.study_read",
                resource_type="xray_study",
                resource_id=study.id,
            )
            session.commit()
            return cls._response(study)

    @classmethod
    def get_study_highlight(cls, actor: User, study_id: str) -> XrayHighlightResponse:
        cls._ensure_enabled()
        init_db()
        with SessionLocal() as session:
            study = cls._authorized_study(session, actor, study_id)
            if study.analysis_status == "failed" or not study.model_outputs:
                return XrayHighlightResponse(study_id=study.id)
            flagged = [
                item
                for item in study.model_outputs
                if item.get("flagged")
                and str(item.get("label", "")).strip().casefold() not in _NO_FINDING_LABELS
            ]
            if not flagged:
                return XrayHighlightResponse(study_id=study.id)
            top = max(flagged, key=lambda item: float(item.get("score", 0.0)))
            target_label = str(top.get("label", ""))
            storage_key = study.image_storage_key
            AuditService.record(
                session,
                actor_user_id=actor.id,
                action="xray_screening.highlight_read",
                resource_type="xray_study",
                resource_id=study.id,
            )
            session.commit()

        content = MedicalDocumentStorage.download(storage_key=storage_key)
        try:
            import torchxrayvision as xrv  # type: ignore[import-untyped]

            model = _load_model(xrv)
            pathologies = list(getattr(model, "pathologies", []))
            target_index = next(
                (i for i, lbl in enumerate(pathologies) if str(lbl) == target_label),
                None,
            )
            if target_index is None:
                return XrayHighlightResponse(study_id=study_id, target_label=target_label)
            tensor = _prepare_tensor(content)
            full_b64, region_b64 = _compute_gradcam_overlay_b64(
                model, tensor, content, target_index
            )
            return XrayHighlightResponse(
                study_id=study_id,
                localization_supported=full_b64 is not None,
                localization_method=(
                    "Grad-CAM (experimental activation map, not a diagnostic boundary)"
                    if full_b64 is not None
                    else None
                ),
                target_label=target_label,
                highlighted_image_base64=full_b64,
                highlighted_region_image_base64=region_b64,
            )
        except Exception:
            logger.exception("Grad-CAM highlight generation failed for study %s", study_id)
            return XrayHighlightResponse(study_id=study_id, target_label=target_label)

    @classmethod
    def create_image_link(cls, actor: User, study_id: str) -> XrayImageLinkResponse:
        cls._ensure_enabled()
        init_db()
        with SessionLocal() as session:
            study = cls._authorized_study(session, actor, study_id)
            ttl = settings.medical_document_signed_url_ttl_seconds
            expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl)
            url = MedicalDocumentStorage.create_download_url(
                storage_key=study.image_storage_key,
                expires_in=ttl,
            )
            AuditService.record(
                session,
                actor_user_id=actor.id,
                action="xray_screening.image_link_created",
                resource_type="xray_study",
                resource_id=study.id,
            )
            session.commit()
            return XrayImageLinkResponse(url=url, expires_at=expires_at)

    @classmethod
    def review_study(
        cls,
        doctor: User,
        study_id: str,
        payload: XrayReviewRequest,
    ) -> XrayStudyResponse:
        cls._ensure_enabled()
        init_db()
        with SessionLocal() as session:
            study = cls._authorized_study(session, doctor, study_id, for_update=True)
            if doctor.role != "doctor" or not cls._is_approved_radiologist(session, doctor.id):
                raise ResourceNotFoundError("Approved radiologist not found.")
            if study.verified_at is not None:
                raise ConflictError("This study has already been reviewed.")

            now = datetime.now(timezone.utc)
            verified_findings = [
                value.strip() for value in payload.verified_findings if value.strip()
            ]
            report_notes = f"Radiologist interpretation:\n{payload.interpretation.strip()}"
            if verified_findings:
                report_notes += "\n\nVerified findings:\n" + "\n".join(
                    f"- {finding}" for finding in verified_findings
                )
            if payload.comments and payload.comments.strip():
                report_notes += "\n\nRadiologist comments:\n" + payload.comments.strip()
            report = MedicalRecord(
                id=str(uuid4()),
                patient_id=study.patient_id,
                created_by_user_id=doctor.id,
                title="Radiologist-verified chest X-ray report",
                category="imaging",
                recorded_on=datetime.now(timezone.utc).date(),
                notes=report_notes,
                created_at=now,
            )
            session.add(report)
            study.radiologist_id = doctor.id
            study.verified_findings = verified_findings
            study.radiologist_interpretation = payload.interpretation.strip()
            study.radiologist_comments = payload.comments.strip() if payload.comments else None
            study.verified_at = now
            study.final_report_id = report.id
            AuditService.record(
                session,
                actor_user_id=doctor.id,
                action="xray_screening.radiologist_verified",
                resource_type="xray_study",
                resource_id=study.id,
            )
            session.commit()
            session.refresh(study)
            return cls._response(study)

    @staticmethod
    def _ensure_enabled() -> None:
        if settings.environment.lower() == "production":
            raise XrayScreeningDisabledError(
                "Experimental chest X-ray screening is unavailable in production."
            )
        if not settings.xray_screening_enabled:
            raise XrayScreeningDisabledError(
                "Experimental chest X-ray screening is disabled on this server."
            )
        if not settings.xray_screening_model_license_acknowledged:
            raise XrayScreeningDisabledError(
                "Review and acknowledge the model-weight terms before enabling X-ray screening."
            )
        if settings.xray_screening_retention_days <= 0:
            raise XrayScreeningDisabledError(
                "Configure a reviewed positive X-ray retention period before enabling screening."
            )

    @staticmethod
    def _validate_image(content: bytes) -> str | None:
        try:
            with Image.open(io.BytesIO(content)) as image:
                if image.format not in {"JPEG", "PNG", "WEBP"}:
                    raise InvalidXrayImageError("Only JPEG, PNG, and WEBP chest X-ray images are accepted.")
                if image.width < 128 or image.height < 128:
                    raise InvalidXrayImageError("The image resolution is too small to process.")
                if image.width * image.height > 40_000_000:
                    raise InvalidXrayImageError("The image dimensions exceed the supported limit.")
                image.load()
                aspect = image.width / max(image.height, 1)
                if aspect < 0.55 or aspect > 1.85:
                    raise InvalidXrayImageError(
                        "This image does not appear to be a chest X-ray (unsupported aspect ratio). "
                        "Please upload a standard chest X-ray radiograph."
                    )

                thumb_rgb = image.convert("RGB").resize((256, 256), Image.Resampling.BILINEAR)
                rgb_arr = np.asarray(thumb_rgb, dtype=np.float32)
                spread = rgb_arr.max(axis=2) - rgb_arr.min(axis=2)
                mean_spread = float(spread.mean())
                high_sat_ratio = float((spread > 35.0).mean())
                if mean_spread > 18.0 or high_sat_ratio > 0.12:
                    raise InvalidXrayImageError(
                        "This image does not appear to be a chest X-ray (color image detected). "
                        "Please upload a grayscale chest X-ray radiograph, not a photo, logo, or screenshot."
                    )

                grayscale = image.convert("L")
                low, high = grayscale.getextrema()
                if low == high:
                    raise InvalidXrayImageError("The image appears blank and cannot be analyzed.")

                gray_arr = np.asarray(
                    grayscale.resize((256, 256), Image.Resampling.BILINEAR),
                    dtype=np.uint8,
                )
                white_bg_ratio = float((gray_arr > 242).mean())
                flat_extremes_ratio = float(((gray_arr < 10) | (gray_arr > 245)).mean())
                unique_levels = int(np.unique(gray_arr).size)
                if white_bg_ratio > 0.45 or flat_extremes_ratio > 0.72 or unique_levels < 45:
                    raise InvalidXrayImageError(
                        "This image does not appear to be a chest X-ray (looks like a document, logo, or graphic). "
                        "Please upload a real chest X-ray radiograph."
                    )

                edge_variance = ImageStat.Stat(
                    grayscale.filter(ImageFilter.FIND_EDGES)
                ).var[0]
                if high - low < 24 or edge_variance < 8:
                    return (
                        "Automated image-quality checks detected low contrast or few image edges. "
                        "Review the original image carefully; this check cannot establish suitability."
                    )
                return None
        except InvalidXrayImageError:
            raise
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise InvalidXrayImageError("The image is corrupted or cannot be decoded.") from exc

    @staticmethod
    def _infer(content: bytes) -> list[dict[str, object]]:
        try:
            import torch
            import torchxrayvision as xrv
            import torchvision

            with Image.open(io.BytesIO(content)) as image:
                pixels = np.asarray(image.convert("L"), dtype=np.float32)
            normalized = xrv.datasets.normalize(pixels, 255)
            transform = torchvision.transforms.Compose(
                [
                    xrv.datasets.XRayCenterCrop(),
                    xrv.datasets.XRayResizer(224),
                ]
            )
            resized = np.ascontiguousarray(transform(normalized[None, ...]))
            batch = torch.from_numpy(resized[None, ...]).float()
            model = _load_model(xrv)
            with torch.inference_mode():
                prediction = model(batch).squeeze(0).detach().cpu().numpy()
            labels = list(model.pathologies)
            if len(prediction) != len(labels):
                raise ValueError("Model output labels do not match output dimensions.")
            results: list[dict[str, object]] = []
            for label, raw_score in zip(labels, prediction, strict=True):
                score = float(raw_score)
                if not np.isfinite(score) or not 0.0 <= score <= 1.0:
                    raise ValueError("Model returned an invalid score.")
                results.append(
                    {
                        "label": str(label),
                        "score": score,
                        "flagged": (
                            score >= _MODEL_OUTPUT_THRESHOLD
                            and str(label).strip().casefold() not in _NO_FINDING_LABELS
                        ),
                    }
                )
            return results
        except XrayModelUnavailableError:
            raise
        except Exception as exc:
            logger.exception("Pretrained chest X-ray model inference failed.")
            raise XrayModelUnavailableError(
                "The pretrained chest X-ray model is unavailable or could not process this image."
            ) from exc

    @classmethod
    def _authorized_study(
        cls,
        session: Session,
        actor: User,
        study_id: str,
        *,
        for_update: bool = False,
    ) -> XrayStudy:
        study = (
            session.scalars(
                select(XrayStudy)
                .where(XrayStudy.id == study_id)
                .with_for_update()
            ).first()
            if for_update
            else session.get(XrayStudy, study_id)
        )
        if study is None or XrayScreeningService._is_expired(study.expires_at):
            raise ResourceNotFoundError("X-ray study not found.")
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
        raise ResourceNotFoundError("X-ray study not found.")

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
        return bool(
            verification
            and "radiolog" in verification.specialty.casefold()
        )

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
    def _response(study: XrayStudy) -> XrayStudyResponse:
        if study.analysis_status == "failed":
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
        return XrayStudyResponse(
            id=study.id,
            patient_id=study.patient_id,
            uploaded_by_user_id=study.uploaded_by_user_id,
            content_type=study.content_type,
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
def _load_model(xrv_module):
    """Load one official pretrained model per worker; never substitute mock outputs."""
    try:
        import torch

        model = xrv_module.models.DenseNet(weights="densenet121-res224-all")
        model.eval()
        return model.to(torch.device("cpu"))
    except Exception as exc:
        logger.exception("Could not load the pretrained TorchXRayVision weights.")
        raise XrayModelUnavailableError(
            "The pretrained chest X-ray model weights could not be loaded."
        ) from exc
