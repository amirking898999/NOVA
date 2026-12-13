"""Image upload handling: validate, strip metadata, re-encode, resize."""
import re
import secrets
from pathlib import Path

from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 40_000_000  # decompression-bomb guard

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
FILENAME_RE = re.compile(r"^[0-9a-f]{24}(-800)?\.webp$")


class UploadError(ValueError):
    pass


def save_image(file_storage, upload_dir):
    """Validate an uploaded image and store a 1600px and an 800px WebP. Returns the base filename."""
    name = (file_storage.filename or "").lower()
    ext = name.rsplit(".", 1)[-1] if "." in name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadError("Upload a JPG, PNG or WebP image.")
    try:
        probe = Image.open(file_storage.stream)
        probe.verify()
        file_storage.stream.seek(0)
        img = Image.open(file_storage.stream)
        fmt = img.format
        img.load()
    except Exception:
        raise UploadError("That file is not a valid image.") from None
    if fmt not in ALLOWED_FORMATS:
        raise UploadError("Upload a JPG, PNG or WebP image.")

    img = ImageOps.exif_transpose(img)  # re-encoding below drops all other metadata
    img = img.convert("RGBA" if "A" in img.getbands() else "RGB")

    upload_dir = Path(upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    token = secrets.token_hex(12)
    for suffix, size in (("", 1600), ("-800", 800)):
        copy = img.copy()
        copy.thumbnail((size, size))
        copy.save(upload_dir / f"{token}{suffix}.webp", "WEBP", quality=82, method=4)
    return f"{token}.webp"


def delete_image(upload_dir, filename):
    if not filename or not FILENAME_RE.match(filename):
        return
    base = filename[:-5]
    for suffix in ("", "-800"):
        path = Path(upload_dir) / f"{base}{suffix}.webp"
        try:
            path.unlink()
        except FileNotFoundError:
            pass
