from io import BytesIO

import pytest
from PIL import Image

from docfix.processors.selfie import process_selfie


def sample(size=(1600, 1200), fmt="JPEG", **kwargs):
    stream = BytesIO()
    Image.new("RGB", size, "blue").save(stream, format=fmt, **kwargs)
    return stream.getvalue()


def test_square_output_and_limit():
    result = process_selfie(sample())
    assert (result.width, result.height) == (1024, 1024)
    assert result.mime_type == "image/jpeg"
    assert result.size == len(result.data)
    with Image.open(BytesIO(result.data)) as image:
        assert image.format == "JPEG"
        assert image.size == (1024, 1024)


def test_no_upscale():
    result = process_selfie(sample((80, 120), "PNG"))
    assert (result.width, result.height) == (80, 80)


def test_exif_removed():
    exif = Image.Exif()
    exif[274] = 6
    exif[270] = "private metadata"
    result = process_selfie(sample((200, 300), exif=exif))
    with Image.open(BytesIO(result.data)) as image:
        assert not image.getexif()
        assert image.size == (200, 200)


@pytest.mark.parametrize("data", [b"", b"invalid", b"x" * (5 * 1024 * 1024 + 1)])
def test_invalid_input(data):
    with pytest.raises(ValueError):
        process_selfie(data)


def test_unsupported_format():
    with pytest.raises(ValueError):
        process_selfie(sample((20, 20), "GIF"))


def test_invalid_policy():
    with pytest.raises(ValueError):
        process_selfie(sample(), quality=1)
