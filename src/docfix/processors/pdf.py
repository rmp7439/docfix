"""Validate existing PDFs conservatively and preserve their exact bytes."""
from io import BytesIO
from math import isfinite
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from .selfie import MAX_INPUT_BYTES, ProcessedFile

MAX_PAGES = 100


def process_pdf(data: bytes) -> ProcessedFile:
    if not data or len(data) > MAX_INPUT_BYTES or not data.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF input")
    try:
        reader = PdfReader(BytesIO(data), strict=True)
        if reader.is_encrypted:
            # Password-protected files cannot be verified or merged downstream.
            raise ValueError("Encrypted PDF is unsupported")
        count = len(reader.pages)
        if not 1 <= count <= MAX_PAGES:
            raise ValueError("Invalid PDF page count")
        for page in reader.pages:
            dimensions = (float(page.mediabox.width), float(page.mediabox.height))
            if any(not isfinite(value) or not 0 < value <= 14400 for value in dimensions):
                raise ValueError("Invalid PDF page dimensions")
    except (PdfReadError, OSError, TypeError, KeyError, RecursionError,
            OverflowError, IndexError, ArithmeticError) as exc:
        raise ValueError("Invalid PDF structure") from exc
    # No rewriting: preserves signatures, annotations, forms and page contents.
    # Structural checks do not guarantee that the file is harmless or readable.
    return ProcessedFile(data, "application/pdf", 0, 0)
