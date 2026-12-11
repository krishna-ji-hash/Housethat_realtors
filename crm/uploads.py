"""Server-side checks for files staff upload through the dashboard."""

import os

from django import forms

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_PDF_BYTES = 15 * 1024 * 1024
MAX_GALLERY_FILES = 20
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_PIXELS = 40_000_000


def validate_image(upload, *, formats=None, extensions=None, label="JPG, PNG or WebP"):
    """Reject anything that is not a real picture within the size limits."""
    allowed_ext = extensions or IMAGE_EXTENSIONS
    allowed_fmt = formats or IMAGE_FORMATS
    name = getattr(upload, "name", "") or ""
    if os.path.splitext(name)[1].lower() not in allowed_ext:
        raise forms.ValidationError(f"{name or 'File'}: upload a {label} image.")
    if upload.size > MAX_IMAGE_BYTES:
        raise forms.ValidationError(f"{name}: images must be 5 MB or smaller.")
    from PIL import Image

    try:
        upload.seek(0)
        with Image.open(upload) as picture:
            picture_format = picture.format
            width, height = picture.size
            picture.verify()
    except Exception as exc:
        raise forms.ValidationError(f"{name}: this file is not a readable image.") from exc
    finally:
        upload.seek(0)
    if picture_format not in allowed_fmt:
        raise forms.ValidationError(f"{name}: upload a {label} image.")
    if width * height > MAX_PIXELS:
        raise forms.ValidationError(f"{name}: the image is too large ({width}×{height}). Resize it below 40 megapixels.")
    return upload


def validate_webp(upload):
    """Banner / hero slots that must stay WebP only."""
    return validate_image(
        upload,
        formats={"WEBP"},
        extensions={".webp"},
        label="WebP",
    )


def validate_pdf(upload):
    name = getattr(upload, "name", "") or ""
    if os.path.splitext(name)[1].lower() != ".pdf":
        raise forms.ValidationError(
            f"{name or 'File'}: brochure must be a PDF (Video & brochure tab)."
        )
    if upload.size > MAX_PDF_BYTES:
        raise forms.ValidationError("Brochure must be a PDF under 15 MB.")
    upload.seek(0)
    header = upload.read(5)
    upload.seek(0)
    if header != b"%PDF-":
        raise forms.ValidationError(
            f"{name or 'File'}: this is not a valid PDF. Upload a PDF in the Video & brochure tab."
        )
    return upload


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.FileField):
    widget = MultipleFileInput

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("required", False)
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        files = [f for f in (data if isinstance(data, (list, tuple)) else [data]) if f]
        if len(files) > MAX_GALLERY_FILES:
            raise forms.ValidationError(f"Upload up to {MAX_GALLERY_FILES} images at a time.")
        errors, cleaned = [], []
        for upload in files:
            try:
                cleaned.append(validate_image(super().clean(upload, initial)))
            except forms.ValidationError as exc:
                errors.extend(exc.messages)
        if errors:
            raise forms.ValidationError(errors)
        return cleaned
