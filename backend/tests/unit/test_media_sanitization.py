"""Unit tests for attachment magic-byte validation, size limits, and EXIF stripping."""

from io import BytesIO
from uuid import uuid4

import pytest
from fastapi import status
from PIL import Image

from app.modules.reporting.media import build_attachment_storage_key, validate_and_sanitize_image
from app.shared.errors import AppError

MAX_TEST_BYTES = 5 * 1024 * 1024


def _make_image_bytes(fmt: str, with_exif: bool = False) -> bytes:
    img = Image.new("RGB", (32, 32), color=(40, 120, 200))
    buf = BytesIO()
    if with_exif and fmt == "JPEG":
        exif = Image.Exif()
        exif[0x010F] = "TestCameraMaker"
        exif[0x0110] = "SecretPhoneModel"
        img.save(buf, format=fmt, exif=exif.tobytes())
    else:
        img.save(buf, format=fmt)
    return buf.getvalue()


@pytest.mark.parametrize(
    ("fmt", "expected_mime", "expected_ext"),
    [
        ("PNG", "image/png", "png"),
        ("JPEG", "image/jpeg", "jpg"),
        ("WEBP", "image/webp", "webp"),
    ],
)
def test_valid_images_accepted(fmt: str, expected_mime: str, expected_ext: str) -> None:
    """PNG, JPEG, and WebP images pass magic-byte and Pillow verification."""
    raw = _make_image_bytes(fmt)
    result = validate_and_sanitize_image(raw, MAX_TEST_BYTES)
    assert result.mime_type == expected_mime
    assert result.extension == expected_ext
    assert result.file_size_bytes == len(result.bytes_data)


def test_jpeg_exif_metadata_is_stripped() -> None:
    """EXIF tags (camera/GPS metadata) must be removed from persisted JPEGs."""
    raw_with_exif = _make_image_bytes("JPEG", with_exif=True)
    with Image.open(BytesIO(raw_with_exif)) as before:
        assert before.getexif().get(0x010F) == "TestCameraMaker"

    sanitized = validate_and_sanitize_image(raw_with_exif, MAX_TEST_BYTES)
    with Image.open(BytesIO(sanitized.bytes_data)) as after:
        assert len(after.getexif()) == 0


def test_spoofed_png_and_empty_file_rejected() -> None:
    """Spoofed executables/text pretending to be images must fail with 422."""
    for bad_payload in [b"", b"MZ\x90\x00not_a_real_png", b"\x89PNG\r\n\x1a\ncorrupted"]:
        with pytest.raises(AppError) as exc_info:
            validate_and_sanitize_image(bad_payload, MAX_TEST_BYTES)
        assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert exc_info.value.code == "INVALID_ATTACHMENT"


def test_oversized_image_rejected() -> None:
    """Files larger than max_bytes must fail with ATTACHMENT_TOO_LARGE."""
    raw = _make_image_bytes("PNG")
    with pytest.raises(AppError) as exc_info:
        validate_and_sanitize_image(raw, max_bytes=10)
    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert exc_info.value.code == "ATTACHMENT_TOO_LARGE"


def test_storage_key_uses_random_uuid() -> None:
    """Generated storage keys use randomized UUIDs and never original filenames."""
    app_id = uuid4()
    rep_id = uuid4()
    key1 = build_attachment_storage_key(app_id, rep_id, "png")
    key2 = build_attachment_storage_key(app_id, rep_id, "png")
    assert key1 != key2
    assert key1.startswith(f"apps/{app_id}/reports/{rep_id}/")
    assert key1.endswith(".png")
