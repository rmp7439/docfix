"""Generate one A4 PDF from a validated document photograph."""
from io import BytesIO

from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from reportlab import rl_config

from .selfie import ProcessedFile, load_image, encode_jpeg

# Set once at import; avoid ASCII85 expansion of JPEG streams.
rl_config.useA85 = 0


def embed_jpeg(data: bytes, width: int, height: int) -> bytes:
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


def process_document(data: bytes, max_dimension: int = 2000,
                     quality: int = 90) -> ProcessedFile:
    """Preserve aspect ratio; prefer a conservative candidate over enlargement."""
    if not 1 <= max_dimension <= 4000 or not 85 <= quality <= 95:
        raise ValueError("Invalid document policy")
    image = load_image(data)
    baseline = encode_jpeg(image, 95, 0)
    # Preserve the original JPEG without generational loss when suitable.
    # Uploaded JPEG metadata may be embedded; only use a sanitized encoding
    # here until a lossless metadata stripping path is available.
    candidate = image.copy()
    candidate.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
    encoded = encode_jpeg(candidate, quality, 0)
    if len(encoded) >= len(baseline):
        encoded, candidate = baseline, image
    pdf = embed_jpeg(encoded, *candidate.size)
    return ProcessedFile(pdf, "application/pdf", *candidate.size)
