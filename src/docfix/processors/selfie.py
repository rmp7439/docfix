"""Conservative square JPEG processing for onboarding portraits."""
from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_INPUT_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 30_000_000
MAX_SIDE = 12_000


@dataclass(frozen=True)
class ProcessedFile:
    data: bytes
    mime_type: str
    width: int
    height: int

    @property
    def size(self) -> int:
        return len(self.data)


def load_image(data: bytes) -> Image.Image:
    """Decode a bounded JPEG or PNG, correcting EXIF orientation."""
    if not data or len(data) > MAX_INPUT_BYTES:
        raise ValueError("Invalid input size")
    try:
        with Image.open(BytesIO(data)) as source:
            if source.format not in {"JPEG", "PNG"}:
                raise ValueError("Unsupported image format")
            if (source.width * source.height > MAX_PIXELS
                    or max(source.size) > MAX_SIDE):
                raise ValueError("Image dimensions exceed limit")
            if getattr(source, "n_frames", 1) != 1:
                raise ValueError("Animated images are unsupported")
            source.load()
            ImageOps.exif_transpose(source, in_place=True)
            oriented = source
            if "A" in oriented.getbands() or "transparency" in oriented.info:
                with oriented.convert("RGBA") as rgba:
                    background = Image.new("RGB", rgba.size, "white")
                    with rgba.getchannel("A") as alpha:
                        background.paste(rgba, mask=alpha)
                result = background
            else:
                result = oriented.convert("RGB")
            result.info.clear()
            return result
    except (OSError, Image.DecompressionBombError, UnidentifiedImageError, SyntaxError, OverflowError) as exc:
        raise ValueError("Invalid image") from exc


def encode_jpeg(image: Image.Image, quality: int, subsampling: int) -> bytes:
    output = BytesIO()
    image.save(output, format="JPEG", quality=quality,
               optimize=True, subsampling=subsampling)
    return output.getvalue()


def process_selfie(data: bytes, max_dimension: int = 1024,
                   quality: int = 90) -> ProcessedFile:
    """Return a metadata-free JPEG with a centered square crop."""
    if not 1 <= max_dimension <= 1024 or not 75 <= quality <= 95:
        raise ValueError("Invalid selfie policy")
    with load_image(data) as image:
        size = min(image.size)
        left = (image.width - size) // 2
        top = (image.height - size) // 2
        with image.crop((left, top, left + size, top + size)) as cropped:
            image.close()
            cropped.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
            encoded = encode_jpeg(cropped, quality, 2)
            # Already compliant square JPEGs need no generational loss if
            # the sanitized original is smaller or the savings are marginal.
            with Image.open(BytesIO(data)) as source:
                compliant = (source.format == "JPEG" and source.mode in {"RGB", "L"}
                             and source.size == cropped.size
                             and source.getexif().get(274, 1) == 1
                             and not source.info.get("icc_profile"))
            if compliant:
                from .document import strip_jpeg_metadata
                original = strip_jpeg_metadata(data)
                if len(encoded) >= len(original) * 0.95:
                    encoded = original
            return ProcessedFile(encoded, "image/jpeg", *cropped.size)
