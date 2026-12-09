"""Conservative square JPEG processing for onboarding portraits."""
from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_INPUT_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 30_000_000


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
            if source.width * source.height > MAX_PIXELS:
                raise ValueError("Image dimensions exceed limit")
            if getattr(source, "n_frames", 1) != 1:
                raise ValueError("Animated images are unsupported")
            oriented = ImageOps.exif_transpose(source)
            if "A" in oriented.getbands() or "transparency" in oriented.info:
                rgba = oriented.convert("RGBA")
                background = Image.new("RGB", rgba.size, "white")
                background.paste(rgba, mask=rgba.getchannel("A"))
                result = background
            else:
                result = oriented.convert("RGB")
            result.info.clear()
            return result
    except (OSError, Image.DecompressionBombError, UnidentifiedImageError) as exc:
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
    image = load_image(data)
    size = min(image.size)
    left = (image.width - size) // 2
    top = (image.height - size) // 2
    image = image.crop((left, top, left + size, top + size))
    image.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
    encoded = encode_jpeg(image, quality, 2)
    # A lossless original is not always a valid square JPEG output.
    # Preserve an already compliant metadata-free JPEG when smaller.
    with Image.open(BytesIO(data)) as source:
        if (source.format == "JPEG" and source.size == image.size
                and source.getexif().get(274, 1) == 1
                and not source.getexif()
                and not any(key in source.info for key in
                            ("exif", "icc_profile", "comment", "xmp", "photoshop"))
                and len(data) < len(encoded)):
            encoded = data
    return ProcessedFile(encoded, "image/jpeg", *image.size)
