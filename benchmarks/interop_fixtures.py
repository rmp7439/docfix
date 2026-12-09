"""Generate synthetic interoperability fixtures, never employee records."""
from io import BytesIO
from pathlib import Path
import sys

from PIL import Image, ImageDraw
from pypdf import PdfWriter

from docfix.processors.document import process_document
from docfix.processors.pdf import process_pdf
from docfix.processors.selfie import process_selfie


def main(folder):
    folder = Path(folder)
    image = Image.new("RGB", (2400, 1800), "white")
    draw = ImageDraw.Draw(image)
    for y in range(30, 1800, 40):
        draw.text((30, y), "SYNTHETIC DOCUMENT 1234567890", fill="black")
    for fmt in ("JPEG", "PNG"):
        out = BytesIO()
        image.save(out, fmt)
        data = out.getvalue()
        (folder / f"document-{fmt.lower()}.pdf").write_bytes(process_document(data).data)
        (folder / f"selfie-{fmt.lower()}.jpg").write_bytes(process_selfie(data).data)
    writer = PdfWriter()
    writer.add_blank_page(595, 842)
    writer.add_blank_page(612, 792)
    out = BytesIO()
    writer.write(out)
    original = out.getvalue()
    preserved = process_pdf(original).data
    assert preserved == original
    (folder / "existing.pdf").write_bytes(preserved)


if __name__ == "__main__":
    main(sys.argv[1])
