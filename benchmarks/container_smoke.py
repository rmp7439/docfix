"""Verify real HTTP transport against a locally running test container."""
from io import BytesIO
from time import sleep
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from PIL import Image
from pypdf import PdfReader

BASE = "http://127.0.0.1:8080"
TOKEN = "ci-only-token-not-a-production-secret"


def main():
    for attempt in range(30):
        try:
            with urlopen(BASE + "/health", timeout=2) as response:
                assert response.status == 200
            break
        except (URLError, TimeoutError, ConnectionError):
            if attempt == 29:
                raise
            sleep(1)

    stream = BytesIO()
    Image.new("RGB", (600, 800), "white").save(stream, "JPEG")
    data = stream.getvalue()
    for kind, mime in (("selfie", "image/jpeg"), ("document", "application/pdf")):
        endpoint = BASE + "/v1/process/" + kind
        headers = {"Content-Type": "image/jpeg"}
        try:
            urlopen(Request(endpoint, data=data, headers=headers), timeout=10)
        except HTTPError as exc:
            assert exc.code == 401
        else:
            raise AssertionError("Unauthenticated processing was allowed")
        headers["Authorization"] = "Bearer " + TOKEN
        with urlopen(Request(endpoint, data=data, headers=headers), timeout=30) as response:
            assert response.status == 200
            assert response.headers.get_content_type() == mime
            assert response.headers["Cache-Control"] == "no-store"
            body = response.read()
            assert int(response.headers["X-Output-Bytes"]) == len(body)
        if kind == "selfie":
            with Image.open(BytesIO(body)) as image:
                assert image.size == (600, 600)
        else:
            assert len(PdfReader(BytesIO(body)).pages) == 1
    print("Container HTTP smoke checks passed")


if __name__ == "__main__":
    main()
