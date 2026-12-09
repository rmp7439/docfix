from io import BytesIO

import pytest
from PIL import Image

from docfix.processors.document import process_document


def sample(size, fmt="JPEG"):
    out = BytesIO()
    Image.new("RGB", size, "white").save(out, format=fmt)
    return out.getvalue()


def test_document_pdf():
    result = process_document(sample((3000, 1500)))
    assert result.mime_type == "application/pdf"
    assert result.data.startswith(b"%PDF-")
    assert result.width / result.height == 2
    assert result.size == len(result.data)


def test_no_upscale():
    result = process_document(sample((80, 120), "PNG"))
    assert (result.width, result.height) == (80, 120)


def test_invalid_document():
    with pytest.raises(ValueError):
        process_document(b"not a document")
