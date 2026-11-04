from io import BytesIO

import pytest
from PIL import Image

from app.services.profile_service import (
    InvalidProfilePhotoError,
    ProfilePhotoTooLargeError,
    ProfileService,
)


def _image_bytes(format_name: str = "PNG", size: tuple[int, int] = (900, 700)) -> bytes:
    output = BytesIO()
    Image.new("RGB", size, color=(30, 150, 160)).save(output, format=format_name)
    return output.getvalue()


def test_profile_photo_is_normalized_to_small_jpeg() -> None:
    normalized = ProfileService._normalize_photo(_image_bytes())

    with Image.open(BytesIO(normalized)) as image:
        assert image.format == "JPEG"
        assert max(image.size) <= 512


def test_profile_photo_rejects_non_image_content() -> None:
    with pytest.raises(InvalidProfilePhotoError, match="valid image"):
        ProfileService._normalize_photo(b"not an image")


def test_profile_photo_rejects_oversized_upload(monkeypatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "profile_photo_max_bytes", 10)
    with pytest.raises(ProfilePhotoTooLargeError, match="5 MB or smaller"):
        ProfileService._normalize_photo(b"x" * 11)
