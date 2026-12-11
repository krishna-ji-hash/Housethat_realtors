import os
import uuid

from django.utils import timezone
from django.utils.deconstruct import deconstructible
from django.utils.text import slugify


@deconstructible
class UploadTo:
    """Store uploads under a dated folder with a random prefix so names can't collide or be guessed."""

    def __init__(self, prefix):
        self.prefix = prefix.strip("/")

    def __call__(self, instance, filename):
        stem, ext = os.path.splitext(os.path.basename(filename))
        safe_stem = slugify(stem)[:40] or "file"
        safe_ext = "".join(ch for ch in ext.lower() if ch.isalnum() or ch == ".")[:6]
        now = timezone.now()
        return f"{self.prefix}/{now:%Y/%m}/{uuid.uuid4().hex[:12]}-{safe_stem}{safe_ext}"

    def __eq__(self, other):
        return isinstance(other, UploadTo) and other.prefix == self.prefix
