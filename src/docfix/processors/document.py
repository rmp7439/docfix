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


def process_document(data: bytes, max_dimension: int = 2000,
                     quality: int = 90) -> ProcessedFile:
    """Compare a conservative candidate with a valid baseline PDF.

    Small documents and larger-than-baseline candidates use the baseline.
    The dimension target is soft: fallback may keep the original dimensions.
    Unmodified JPEG embedding can retain source metadata; the optimized
    encoding and normalized PNG baseline discard image metadata.
    """
    if not 1 <= max_dimension <= 4000 or not 85 <= quality <= 95:
        raise ValueError("Invalid document policy")
    image = load_image(data)

    with Image.open(BytesIO(data)) as source:
        direct = (source.format == "JPEG" and source.mode in {"RGB", "L"}
                  and source.getexif().get(274, 1) == 1)
    if direct:
        baseline = embed_image(data, *image.size)
    else:
        # Preserve pixels after orientation and color/alpha normalization.
        reference = BytesIO()
        image.save(reference, format="PNG")
        baseline = embed_image(reference.getvalue(), *image.size)

    if len(baseline) <= SMALL_DOCUMENT_BYTES:
        return ProcessedFile(baseline, "application/pdf", *image.size)

    candidate = image.copy()
    candidate.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
    encoded = encode_jpeg(candidate, quality, 0)
    pdf = embed_image(encoded, *candidate.size)
    if len(pdf) >= len(baseline):
        return ProcessedFile(baseline, "application/pdf", *image.size)
    return ProcessedFile(pdf, "application/pdf", *candidate.size)
