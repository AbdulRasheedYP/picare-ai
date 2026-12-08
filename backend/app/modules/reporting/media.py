"""reporting.media: Magic-byte validation and EXIF metadata stripping for screenshots."""

from dataclasses import dataclass
from io import BytesIO
from uuid import UUID, uuid4

from fastapi import status
from PIL import Image, ImageOps, UnidentifiedImageError

from app.shared.errors import AppError

ALLOWED_FORMATS: dict[str, tuple[str, str]] = {
    "PNG": ("image/png", "png"),
    "JPEG": ("image/jpeg", "jpg"),
    "WEBP": ("image/webp", "webp"),
}


@dataclass(frozen=True, slots=True)
class SanitizedImage:
    """Validated and EXIF-stripped image ready for storage."""

    bytes_data: bytes
    mime_type: str
    extension: str
    file_size_bytes: int


def _matches_magic_bytes(raw_bytes: bytes) -> bool:
    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return True
    if raw_bytes.startswith(b"\xff\xd8\xff"):
        return True
    if len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP":
        return True
    return False


def validate_and_sanitize_image(raw_bytes: bytes, max_bytes: int) -> SanitizedImage:
    """Validate image magic bytes, size limit, and strip EXIF metadata via Pillow."""
    if not raw_bytes:
        raise AppError(
            code="INVALID_ATTACHMENT",
            message="Uploaded image file is empty.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    if len(raw_bytes) > max_bytes:
        raise AppError(
            code="ATTACHMENT_TOO_LARGE",
            message=f"Attachment exceeds maximum allowed size of {max_bytes} bytes.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    if not _matches_magic_bytes(raw_bytes):
        raise AppError(
            code="INVALID_ATTACHMENT",
            message="Unsupported file signature. Only PNG, JPEG, and WebP images are allowed.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    try:
        with Image.open(BytesIO(raw_bytes)) as verified:
            verified.verify()

        with Image.open(BytesIO(raw_bytes)) as img:
            img_format = (img.format or "").upper()
            if img_format not in ALLOWED_FORMATS:
                raise AppError(
                    code="INVALID_ATTACHMENT",
                    message="Only PNG, JPEG, and WebP image formats are permitted.",
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                )
            mime_type, ext = ALLOWED_FORMATS[img_format]
            transposed = ImageOps.exif_transpose(img)
            if img_format == "JPEG" and transposed.mode not in ("RGB", "L"):
                transposed = transposed.convert("RGB")

            output = BytesIO()
            transposed.save(output, format=img_format)
            cleaned_bytes = output.getvalue()
    except AppError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise AppError(
            code="INVALID_ATTACHMENT",
            message="Uploaded file could not be decoded as a valid image.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        ) from exc

    return SanitizedImage(
        bytes_data=cleaned_bytes,
        mime_type=mime_type,
        extension=ext,
        file_size_bytes=len(cleaned_bytes),
    )


def build_attachment_storage_key(application_id: UUID, report_id: UUID, extension: str) -> str:
    """Build a randomized UUID object key free of user-supplied filenames."""
    return f"apps/{application_id}/reports/{report_id}/{uuid4().hex}.{extension}"
