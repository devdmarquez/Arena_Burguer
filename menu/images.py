from io import BytesIO
from pathlib import PurePath
from django.core.files.base import ContentFile
import uuid
import warnings

from django.core.exceptions import ValidationError
from PIL import Image, ImageOps, UnidentifiedImageError


def burger_photo_path(instance, filename):
    # Independiente del nombre del producto, sin colisiones ni caché de la foto anterior.
    return f"hamburguesas/{uuid.uuid4().hex}{PurePath(filename).suffix.lower()}"


def product_photo_path(instance, filename):
    return f"productos/{uuid.uuid4().hex}{PurePath(filename).suffix.lower()}"


def about_photo_path(instance, filename):
    return f"nosotros/{uuid.uuid4().hex}{PurePath(filename).suffix.lower()}"


def validate_burger_photo(value):
    if value.size > 5 * 1024 * 1024:
        raise ValidationError("La foto debe pesar como máximo 5 MB.")
    formats = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}
    expected = formats.get(PurePath(value.name).suffix.lower())
    if not expected:
        raise ValidationError("Elegí una foto JPG, PNG o WebP.")
    try:
        value.seek(0)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(value) as photo:
                if photo.format != expected:
                    raise ValidationError("El contenido de la foto no coincide con su extensión.")
                if photo.width * photo.height > 16_000_000:
                    raise ValidationError("La foto debe tener como máximo 16 megapíxeles.")
                if getattr(photo, "is_animated", False):
                    raise ValidationError("Elegí una foto sin animación.")
                photo.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError,
            Image.DecompressionBombWarning) as exc:
        raise ValidationError("No se pudo leer la foto. Elegí una imagen JPG, PNG o WebP válida.") from exc
    finally:
        value.seek(0)


# El nombre único del original cambia al reemplazarlo en administración.
def preview_name(photo, width):
    return f"previews/{photo.name}.{width}.webp"


def prepare_previews(photo, widths):
    missing = [width for width in widths if not photo.storage.exists(preview_name(photo, width))]
    if not missing:
        return
    with photo.storage.open(photo.name, "rb") as source, Image.open(source) as uploaded:
        image = ImageOps.exif_transpose(uploaded)
        for width in missing:
            if image.width < width:
                continue
            height = max(1, round(image.height * width / image.width))
            preview = image.resize((width, height), Image.Resampling.LANCZOS)
            stream = BytesIO()
            preview.convert("RGBA" if "A" in preview.getbands() or "transparency" in preview.info else "RGB").save(
                stream, format="WEBP", quality=82, method=6)
            photo.storage.save(preview_name(photo, width), ContentFile(stream.getvalue()))


def preview_url(photo, width):
    name = preview_name(photo, width)
    return photo.storage.url(name) if photo.storage.exists(name) else photo.url
