from io import BytesIO

import pytest
from PIL import Image
from docfix.processors.document import strip_jpeg_metadata, process_document
from docfix.processors.selfie import process_selfie


@pytest.mark.parametrize("progressive", [False, True])
def test_jpeg_metadata_stripping_preserves_decoded_pixels(progressive):
    out = BytesIO()
    exif = Image.Exif()
    exif[270] = "private-test-marker"
    Image.effect_noise((200, 150), 30).convert("RGB").save(
        out, "JPEG", exif=exif, progressive=progressive)
    data = out.getvalue()
    clean = strip_jpeg_metadata(data + b"private-trailing-data")
    assert b"private-test-marker" not in clean
    assert b"private-trailing-data" not in clean
    with Image.open(BytesIO(data)) as original, Image.open(BytesIO(clean)) as result:
        assert original.tobytes() == result.tobytes()
    assert b"private-test-marker" not in process_document(data).data


def test_oversized_dimension():
    out = BytesIO()
    Image.new("RGB", (12001, 1)).save(out, "PNG")
    with pytest.raises(ValueError):
        process_selfie(out.getvalue())


def test_truncated_jpeg():
    out = BytesIO()
    Image.effect_noise((200, 200), 30).convert("RGB").save(out, "JPEG")
    with pytest.raises(ValueError):
        process_document(out.getvalue()[:1000])


def test_transparency_flattened():
    out = BytesIO()
    Image.new("RGBA", (20, 20), (0, 0, 0, 0)).save(out, "PNG")
    result = process_selfie(out.getvalue())
    with Image.open(BytesIO(result.data)) as image:
        assert image.getpixel((10, 10)) == (255, 255, 255)


def test_oriented_document_preserves_pixel_layout():
    from pypdf import PdfReader
    image = Image.new("RGB", (60, 100), "white")
    image.paste("red", (0, 0, 30, 50))
    exif = Image.Exif()
    exif[274] = 6
    stream = BytesIO()
    image.save(stream, "JPEG", quality=95, exif=exif)
    result = process_document(stream.getvalue())
    assert (result.width, result.height) == (100, 60)
    page = PdfReader(BytesIO(result.data)).pages[0]
    embedded = page.images[0].image.convert("RGB")
    assert embedded.width == 100 and embedded.height == 60
    r, g, b = embedded.getpixel((75, 15))
    assert r > 200 and g < 50 and b < 50


def test_small_square_selfie_preserves_original_pixels():
    out = BytesIO()
    exif = Image.Exif()
    exif[270] = "private-marker"
    Image.effect_noise((120, 120), 20).convert("RGB").save(
        out, "JPEG", quality=45, exif=exif)
    original = out.getvalue()
    result = process_selfie(original)
    assert result.size <= len(original)
    assert b"private-marker" not in result.data
    with Image.open(BytesIO(original)) as a, Image.open(BytesIO(result.data)) as b:
        assert a.tobytes() == b.tobytes()


def test_document_marginal_savings_preserve_baseline(monkeypatch):
    import docfix.processors.document as module
    out = BytesIO()
    Image.new("RGB", (100, 100), "white").save(out, "JPEG")
    monkeypatch.setattr(module, "SMALL_DOCUMENT_BYTES", 0)
    outputs = iter([b"a" * 1000, b"b" * 980])
    monkeypatch.setattr(module, "embed_image", lambda *args: next(outputs))
    assert module.process_document(out.getvalue()).data == b"a" * 1000
