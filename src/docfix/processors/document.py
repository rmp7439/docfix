"""Generate a single A4 PDF from a validated document photograph."""
from io import BytesIO

from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from reportlab import rl_config

from .selfie import ProcessedFile, load_image, encode_jpeg

# Set once at import; avoid ASCII85 expansion of JPEG streams.
rl_config.useA85 = 0
SMALL_DOCUMENT_BYTES = 250_000


def embed_image(data: bytes, width: int, height: int) -> bytes:
    """Fit the image to an A4 page without rasterizing the blank margins."""
    output = BytesIO()
    page_width, page_height = A4
    scale = min(page_width / width, page_height / height)
    w, h = width * scale, height * scale
    pdf = Canvas(output, pagesize=A4, pageCompression=1)
    pdf.drawImage(ImageReader(BytesIO(data)), (page_width-w)/2,
                  (page_height-h)/2, width=w, height=h)
    pdf.showPage()
    pdf.save()
    return output.getvalue()


def strip_jpeg_metadata(data: bytes) -> bytes:
    """Remove APP metadata and comments before embedding a decoded JPEG.

    Preserve JFIF, ICC and Adobe markers needed for color interpretation.
    Scan all marker segments, including between progressive scans.
    Entropy-coded bytes, stuffed FF bytes and restart markers are unchanged.
    """
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("Invalid JPEG")
    out = bytearray(data[:2])
    pos = 2
    in_scan = False
    while pos < len(data):
        if in_scan:
            end = data.find(b"\xff", pos)
            if end < 0:
                raise ValueError("Missing JPEG end marker")
            out.extend(data[pos:end])
            pos = end
        if data[pos] != 255:
            raise ValueError("Invalid JPEG marker")
        start = pos
        while pos < len(data) and data[pos] == 255:
            pos += 1
        if pos == len(data):
            raise ValueError("Truncated JPEG marker")
        marker = data[pos]
        pos += 1
        if in_scan and (marker == 0 or 0xD0 <= marker <= 0xD7):
            out.extend(data[start:pos])
            continue
        in_scan = False
        if marker == 0xD9:
            out.extend(data[start:pos])
            return bytes(out)
        if marker == 0x01:
            out.extend(data[start:pos])
            continue
        if marker == 0 or marker == 0xD8 or 0xD0 <= marker <= 0xD7:
            raise ValueError("Unexpected JPEG marker")
        length = int.from_bytes(data[pos:pos+2], "big")
        end = pos + length
        if length < 2 or end > len(data):
            raise ValueError("Invalid JPEG segment")
        payload = data[pos+2:end]
        keep_app = ((marker == 0xE0 and payload.startswith(b"JFIF\x00"))
                    or (marker == 0xE2 and payload.startswith(b"ICC_PROFILE\x00"))
                    or (marker == 0xEE and payload.startswith(b"Adobe")))
        if marker != 0xFE and (not 0xE0 <= marker <= 0xEF or keep_app):
            out.extend(data[start:end])
        pos = end
        in_scan = marker == 0xDA
    raise ValueError("Missing JPEG end marker")


def process_document(data: bytes, max_dimension: int = 2000,
                     quality: int = 90) -> ProcessedFile:
    """Compare a conservative candidate with a valid baseline PDF.

    Small documents and candidates saving less than 5% use the baseline.
    The dimension target is soft: fallback may keep the original dimensions.
    JPEG baselines strip metadata segments without re-encoding pixels.
    Color profile and Adobe color transform markers are preserved.
    """
    if not 1 <= max_dimension <= 4000 or not 85 <= quality <= 95:
        raise ValueError("Invalid document policy")
    with load_image(data) as image:
        original_size = image.size
        with Image.open(BytesIO(data)) as source:
            direct = (source.format == "JPEG" and source.mode in {"RGB", "L"}
                      and source.getexif().get(274, 1) == 1)
        if direct:
            reference = strip_jpeg_metadata(data)
        else:
            # Preserve pixels after orientation and color/alpha normalization.
            with BytesIO() as stream:
                image.save(stream, format="PNG")
                reference = stream.getvalue()

        # Avoid holding a full-resolution decoded image while ReportLab
        # decodes the baseline. The reference bytes preserve the fallback.
        image.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
        candidate_size = image.size
        encoded = encode_jpeg(image, quality, 0)

    baseline = embed_image(reference, *original_size)
    del reference
    if len(baseline) <= SMALL_DOCUMENT_BYTES:
        return ProcessedFile(baseline, "application/pdf", *original_size)

    pdf = embed_image(encoded, *candidate_size)
    if len(pdf) >= len(baseline) * 0.95:
        return ProcessedFile(baseline, "application/pdf", *original_size)
    return ProcessedFile(pdf, "application/pdf", *candidate_size)
