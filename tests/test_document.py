from io import BytesIO

import pytest
from PIL import Image
from pypdf import PdfReader

from docfix.processors.document import embed_image, process_document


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
    page = PdfReader(BytesIO(result.data)).pages[0]
    assert float(page.mediabox.width) == pytest.approx(595.28, abs=.1)
    assert float(page.mediabox.height) == pytest.approx(841.89, abs=.1)
    assert len(page.images) == 1


def test_direct_jpeg_embedding_and_size():
    data = sample((800, 600))
    baseline = embed_image(data, 800, 600)
    result = process_document(data)
    assert result.size <= len(baseline)
    assert result.size < len(data) + 5000
    page = PdfReader(BytesIO(result.data)).pages[0]
    xobjects = page["/Resources"]["/XObject"]
    image = next(iter(xobjects.values())).get_object()
    assert "/DCTDecode" in image["/Filter"]


def test_large_photo_reduction():
    image = Image.effect_noise((2400, 1800), 35).convert("RGB")
    out = BytesIO()
    image.save(out, format="JPEG", quality=98)
    data = out.getvalue()
    result = process_document(data)
    assert result.size < len(embed_image(data, *image.size))
    assert max(result.width, result.height) <= 2000


def test_no_upscale():
    result = process_document(sample((80, 120), "PNG"))
    assert (result.width, result.height) == (80, 120)


def test_invalid_document():
    with pytest.raises(ValueError):
        process_document(b"not a document")


def test_orientation():
    out = BytesIO()
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (100, 200), "white").save(out, "JPEG", exif=exif)
    result = process_document(out.getvalue())
    assert (result.width, result.height) == (200, 100)
