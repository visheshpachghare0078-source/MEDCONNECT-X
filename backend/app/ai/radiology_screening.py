"""Experimental AI-assisted chest X-ray screening using TorchXRayVision DenseNet-121."""

from __future__ import annotations

import base64
from io import BytesIO
import logging
import threading
from typing import Any

import math
from PIL import Image, ImageDraw, UnidentifiedImageError

logger = logging.getLogger(__name__)

MODEL_NAME = "TorchXRayVision DenseNet-121 (densenet121-res224-all)"
MODEL_LICENSE = "Apache-2.0 (TorchXRayVision)"
FLAGGED_THRESHOLD = 0.50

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


def _compute_gradcam_overlay_b64(
    model: Any, tensor: Any, content: bytes, target_index: int
) -> tuple[str | None, str | None]:
    """Compute genuine Grad-CAM spatial activation overlay + zoomed region crop from DenseNet-121.

    Returns (full_overlay_b64, zoomed_region_b64) only when real gradients are computed.
    """
    import numpy as np
    import torch
    import torch.nn.functional as F

    features_layer = getattr(model, "features", None)
    if features_layer is None:
        return None, None

    activations: list[Any] = []

    def _fwd_hook(_mod: Any, _inp: Any, out: Any) -> None:
        out.retain_grad()
        activations.append(out)

    h_fwd = features_layer.register_forward_hook(_fwd_hook)
    try:
        model.zero_grad(set_to_none=True)
        grad_tensor = tensor.clone().detach().requires_grad_(True)
        logits = model(grad_tensor)
        score = logits[0, target_index]
        score.backward()

        if not activations or activations[0].grad is None:
            return None, None
        act = activations[0].detach()
        grad = activations[0].grad.detach()
        weights = grad.mean(dim=(2, 3), keepdim=True)
        cam = torch.relu((weights * act).sum(dim=1, keepdim=True))
        cam_max = float(cam.max())
        if cam_max <= 1e-8:
            return None, None
        cam = cam / cam_max

        with Image.open(BytesIO(content)) as orig_img:
            orig_rgb = orig_img.convert("RGB")
            w, h = orig_rgb.size
            orig_arr = np.asarray(orig_rgb, dtype=np.float32)

        upsampled = F.interpolate(cam, size=(h, w), mode="bilinear", align_corners=False)
        heat = upsampled[0, 0].cpu().numpy()

        # Blend translucent warm highlight where activation > 0.35
        mask = np.clip((heat - 0.35) / 0.65, 0.0, 1.0)[..., None] * 0.55
        overlay_color = np.zeros_like(orig_arr)
        overlay_color[..., 0] = 255.0
        overlay_color[..., 1] = np.clip((1.0 - heat) * 220.0, 0.0, 220.0)
        overlay_color[..., 2] = 30.0

        blended = np.clip(orig_arr * (1.0 - mask) + overlay_color * mask, 0.0, 255.0).astype(
            np.uint8
        )
        blended_img = Image.fromarray(blended, mode="RGB")

        # Draw an arrow pointing directly to the peak Grad-CAM activation pixel.
        peak_y, peak_x = np.unravel_index(int(np.argmax(heat)), heat.shape)
        peak_x, peak_y = int(peak_x), int(peak_y)

        def _draw_attention_arrow(img: Image.Image, tx: int, ty: int) -> None:
            iw, ih = img.size
            draw = ImageDraw.Draw(img)
            # Start shaft from whichever quadrant keeps it comfortably inside frame.
            offset = max(min(iw, ih) // 5, 22)
            sx = tx - offset if tx >= iw // 2 else tx + offset
            sy = ty - offset if ty >= ih // 2 else ty + offset
            sx = max(6, min(iw - 7, sx))
            sy = max(6, min(ih - 7, sy))
            line_w = max(min(iw, ih) // 110, 3)
            # Outline for contrast over both bright bone and dark lung fields.
            draw.line((sx, sy, tx, ty), fill=(0, 0, 0), width=line_w + 3)
            draw.line((sx, sy, tx, ty), fill=(0, 255, 230), width=line_w)
            angle = math.atan2(ty - sy, tx - sx)
            head_len = max(line_w * 4, 12)
            p1 = (
                tx - head_len * math.cos(angle - math.pi / 6),
                ty - head_len * math.sin(angle - math.pi / 6),
            )
            p2 = (
                tx - head_len * math.cos(angle + math.pi / 6),
                ty - head_len * math.sin(angle + math.pi / 6),
            )
            draw.polygon([(tx, ty), p1, p2], fill=(0, 255, 230), outline=(0, 0, 0))

        full_annotated = blended_img.copy()
        _draw_attention_arrow(full_annotated, peak_x, peak_y)
        out_buf = BytesIO()
        full_annotated.save(out_buf, format="PNG")
        full_b64 = base64.b64encode(out_buf.getvalue()).decode("ascii")

        # Crop zoomed view of the genuinely activated region (heat >= 0.45)
        ys, xs = np.where(heat >= 0.45)
        region_b64: str | None = None
        if ys.size > 0 and xs.size > 0:
            pad_x = max(int(w * 0.08), 16)
            pad_y = max(int(h * 0.08), 16)
            x1 = max(int(xs.min()) - pad_x, 0)
            y1 = max(int(ys.min()) - pad_y, 0)
            x2 = min(int(xs.max()) + pad_x + 1, w)
            y2 = min(int(ys.max()) + pad_y + 1, h)
            crop = blended_img.crop((x1, y1, x2, y2))
            _draw_attention_arrow(crop, peak_x - x1, peak_y - y1)
            reg_buf = BytesIO()
            crop.save(reg_buf, format="PNG")
            region_b64 = base64.b64encode(reg_buf.getvalue()).decode("ascii")

        return full_b64, region_b64
    except Exception as exc:
        logger.warning("Grad-CAM generation skipped: %s", type(exc).__name__)
        return None, None
    finally:
        h_fwd.remove()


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
        top_flagged_idx: int | None = None
        top_flagged_score = -1.0
        for idx, (label, raw_score) in enumerate(zip(pathologies, preds)):
            if not label:
                continue
            score = round(float(raw_score), 4)
            flagged = score >= FLAGGED_THRESHOLD
            if flagged:
                any_flagged = True
                if score > top_flagged_score:
                    top_flagged_score = score
                    top_flagged_idx = idx
            findings.append({"label": str(label), "score": score, "flagged": flagged})

        highlighted_b64: str | None = None
        highlighted_region_b64: str | None = None
        if top_flagged_idx is not None:
            highlighted_b64, highlighted_region_b64 = _compute_gradcam_overlay_b64(
                model, tensor, content, top_flagged_idx
            )

        findings.sort(key=lambda item: item["score"], reverse=True)
        return {
            "model_name": MODEL_NAME,
            "model_license": MODEL_LICENSE,
            "experimental": True,
            "localization_supported": highlighted_b64 is not None,
            "localization_method": (
                "Grad-CAM (experimental activation map, not a diagnostic boundary)"
                if highlighted_b64 is not None
                else None
            ),
            "highlighted_image_base64": highlighted_b64,
            "highlighted_region_image_base64": highlighted_region_b64,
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
