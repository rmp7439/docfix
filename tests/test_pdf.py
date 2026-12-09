from io import BytesIO

import pytest
from pypdf import PdfWriter, PdfReader
from docfix.processors.pdf import process_pdf


def test_preserves_exact_bytes_and_pages():
    stream = BytesIO()
    writer = PdfWriter()
    for _ in range(2):
        writer.add_blank_page(width=595, height=842)
    writer.write(stream)
    data = stream.getvalue()
    result = process_pdf(data)
    assert result.data == data
    assert len(PdfReader(BytesIO(result.data)).pages) == 2


def test_reject_encrypted():
    stream = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    writer.encrypt("password")
    writer.write(stream)
    with pytest.raises(ValueError):
        process_pdf(stream.getvalue())


@pytest.mark.parametrize("data", [b"", b"not pdf", b"%PDF-1.7\ninvalid"])
def test_invalid_pdf(data):
    with pytest.raises(ValueError):
        process_pdf(data)
