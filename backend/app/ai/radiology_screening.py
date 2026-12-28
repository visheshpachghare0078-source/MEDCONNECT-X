"""Experimental AI-assisted chest X-ray screening using TorchXRayVision DenseNet-121."""

from __future__ import annotations

from io import BytesIO
import logging
import threading
from typing import Any

from PIL import Image, UnidentifiedImageError

logger = logging.getLogger(__name__)

MODEL_NAME = "TorchXRayVision DenseNet-121 (densenet121-res224-all)"
MODEL_LICENSE = "Apache-2.0 (TorchXRayVision)"
FLAGGED_THRESHOLD = 0.55

FLAGGED_MESSAGE = (
    "Potential finding flagged by an experimental AI model. "
    "This is not a confirmed diagnosis. Radiologist verification is required."
)
NOT_FLAGGED_MESSAGE = (
    "No finding flagged by this AI model. "
    "This does not rule out disease. Radiologist review is still required."
)
UNAVAILABLE_MESSAGE = (
    "Experimental AI screening is currently unavailable. "
    "Original image preserved for normal radiologist review."
)

_MODEL_LOCK = threading.Lock()
_CACHED_MODEL: Any = None
_MODEL_LOAD_FAILED = False


def supported_imaging_capabilities() -> list[dict[str, Any]]:
    """Return supported vs future-scope imaging modalities without faking unimplemented AI."""
    return [
        {
            "modality": "chest_xray",
            "supported": True,
            "status": "experimental_screening",
            "notes": (
                f"{MODEL_NAME} experimental screening; requires radiologist verification. "
                "Localization heatmaps are not enabled."
            ),
        },
        {
            "modality": "ct",
            "supported": False,
            "status": "planned_future_scope",
            "notes": "CT scan AI analysis is planned for future integration and not yet active.",
        },
        {
            "modality": "mri",
            "supported": False,
            "status": "planned_future_scope",
            "notes": "MRI AI analysis is planned for future integration and not yet active.",
        },
        {
            "modality": "ecg",
            "supported": False,
            "status": "planned_future_scope",
            "notes": "ECG AI analysis is planned for future integration and not yet active.",
        },
    ]


def validate_xray_image_bytes(content: bytes) -> tuple[int, int]:
    """Verify bytes decode as a real raster image and return (width, height)."""
    try:
        with Image.open(BytesIO(content)) as img:
            img.verify()
        with Image.open(BytesIO(content)) as img:
            return img.size
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError("Uploaded file is not a valid image.") from exc


def _load_densenet_model() -> Any:
    """Lazy-load TorchXRayVision DenseNet-121 with thread safety."""
    global _CACHED_MODEL, _MODEL_LOAD_FAILED
    if _CACHED_MODEL is not None:
        return _CACHED_MODEL
    if _MODEL_LOAD_FAILED:
        return None
    with _MODEL_LOCK:
        if _CACHED_MODEL is not None:
            return _CACHED_MODEL
        if _MODEL_LOAD_FAILED:
            return None
        try:
            import torchxrayvision as xrv  # type: ignore[import-untyped]

            model = xrv.models.DenseNet(weights="densenet121-res224-all")
            model.eval()
            _CACHED_MODEL = model
            return _CACHED_MODEL
        except Exception as exc:
            _MODEL_LOAD_FAILED = True
            logger.warning("TorchXRayVision DenseNet-121 unavailable: %s", type(exc).__name__)
            return None


def _prepare_tensor(content: bytes) -> Any:
    """Convert image bytes into a normalized 1x1x224x224 TorchXRayVision tensor."""
    import numpy as np
    import torch
    import torch.nn.functional as F

    with Image.open(BytesIO(content)) as img:
        gray = img.convert("L")
        arr = np.asarray(gray, dtype=np.float32)

    # TorchXRayVision expects intensity scaled to [-1024, 1024].
    max_val = float(arr.max()) if arr.size else 255.0
    scale = 65535.0 if max_val > 255.0 else 255.0
    normalized = (2.0 * (arr / max(scale, 1.0)) - 1.0) * 1024.0
    tensor = torch.from_numpy(normalized).unsqueeze(0).unsqueeze(0)
    resized = F.interpolate(tensor, size=(224, 224), mode="bilinear", align_corners=False)
    return resized


def screen_chest_xray(content: bytes, *, scan_type: str = "chest_xray") -> dict[str, Any]:
    """Run experimental chest X-ray screening; never invent findings on failure."""
    if scan_type != "chest_xray":
        return {
            "model_name": MODEL_NAME,
            "model_license": MODEL_LICENSE,
            "experimental": True,
            "localization_supported": False,
            "status": "not_applicable",
            "message": (
                f"Automated AI screening is only configured for chest X-rays, not '{scan_type}'. "
                "Radiologist review is required."
            ),
            "findings": [],
        }

    try:
        validate_xray_image_bytes(content)
    except ValueError:
        return {
            "model_name": MODEL_NAME,
            "model_license": MODEL_LICENSE,
            "experimental": True,
            "localization_supported": False,
            "status": "failed",
            "message": UNAVAILABLE_MESSAGE,
            "findings": [],
        }

    model = _load_densenet_model()
    if model is None:
        return {
            "model_name": MODEL_NAME,
            "model_license": MODEL_LICENSE,
            "experimental": True,
            "localization_supported": False,
            "status": "unavailable",
            "message": UNAVAILABLE_MESSAGE,
            "findings": [],
        }

    try:
        import torch

        tensor = _prepare_tensor(content)
        with torch.no_grad():
            preds = model(tensor)[0].detach().cpu().tolist()

        pathologies = list(getattr(model, "pathologies", []))
        findings: list[dict[str, Any]] = []
        any_flagged = False
        for label, raw_score in zip(pathologies, preds):
            if not label:
                continue
            score = round(float(raw_score), 4)
            flagged = score >= FLAGGED_THRESHOLD
            if flagged:
                any_flagged = True
            findings.append({"label": str(label), "score": score, "flagged": flagged})

        findings.sort(key=lambda item: item["score"], reverse=True)
        return {
            "model_name": MODEL_NAME,
            "model_license": MODEL_LICENSE,
            "experimental": True,
            "localization_supported": False,
            "status": "completed",
            "message": FLAGGED_MESSAGE if any_flagged else NOT_FLAGGED_MESSAGE,
            "findings": findings,
        }
    except Exception as exc:
        logger.warning("Chest X-ray screening failed: %s", type(exc).__name__)
        return {
            "model_name": MODEL_NAME,
            "model_license": MODEL_LICENSE,
            "experimental": True,
            "localization_supported": False,
            "status": "failed",
            "message": UNAVAILABLE_MESSAGE,
            "findings": [],
        }
