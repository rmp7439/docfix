from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfWriter

from docfix.api import create_app

TOKEN = "a" * 40
AUTH = {"Authorization": "Bearer " + TOKEN}


@pytest.fixture
def client():
    with TestClient(create_app(TOKEN)) as value:
        yield value


def image_bytes():
    output = BytesIO()
    Image.new("RGB", (200, 300), "white").save(output, "JPEG")
    return output.getvalue()


def test_missing_token(monkeypatch):
    monkeypatch.delenv("DOCFIX_API_TOKEN", raising=False)
    with pytest.raises(RuntimeError):
        create_app()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_unauthorized(client):
    response = client.post("/v1/process/selfie", content=image_bytes(),
                           headers={"Content-Type": "image/jpeg"})
    assert response.status_code == 401


@pytest.mark.parametrize("kind,mime", [("selfie", "image/jpeg"), ("document", "application/pdf")])
def test_process(client, kind, mime):
    response = client.post("/v1/process/" + kind, content=image_bytes(),
                           headers={**AUTH, "Content-Type": "image/jpeg"})
    assert response.status_code == 200
    assert response.headers["content-type"] == mime
    assert response.headers["cache-control"] == "no-store"
    assert int(response.headers["x-output-bytes"]) == len(response.content)


def test_passthrough_pdf(client):
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    writer.write(output)
    data = output.getvalue()
    response = client.post("/v1/process/document", content=data,
                           headers={**AUTH, "Content-Type": "application/pdf"})
    assert response.status_code == 200
    assert response.content == data


def test_wrong_content_type(client):
    response = client.post("/v1/process/document", content=image_bytes(),
                           headers={**AUTH, "Content-Type": "application/pdf"})
    assert response.status_code == 415


def test_size_limit(client):
    response = client.post("/v1/process/document", content=b"x" * (5*1024*1024 + 1),
                           headers={**AUTH, "Content-Type": "image/jpeg"})
    assert response.status_code == 413


def test_invalid_image(client):
    response = client.post("/v1/process/selfie", content=b"\xff\xd8\xffbad",
                           headers={**AUTH, "Content-Type": "image/jpeg"})
    assert response.status_code == 422
