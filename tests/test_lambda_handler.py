from io import BytesIO
import hashlib

import pytest
from PIL import Image
from pypdf import PdfWriter, PdfReader

from docfix.lambda_handler import process_job, handler
from docfix.processors.selfie import MAX_INPUT_BYTES, ProcessedFile

JOB = "a" * 32
BUCKET = "test-private-staging"


class FakeS3:
    def __init__(self, data, mime):
        self.body = BytesIO(data)
        self.data = data
        self.mime = mime
        self.writes = []
        self.reads = []

    def get_object(self, **kwargs):
        self.reads.append(kwargs)
        return {"Body": self.body, "ContentLength": len(self.data),
                "ContentType": self.mime}

    def put_object(self, **kwargs):
        self.writes.append(kwargs)


def event(data, mime="image/jpeg", kind="document"):
    return {"version": 1, "job_id": JOB, "kind": kind, "mime_type": mime,
            "input_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def jpeg():
    stream = BytesIO()
    Image.new("RGB", (300, 400), "white").save(stream, "JPEG")
    return stream.getvalue()


@pytest.mark.parametrize("kind,mime", [("selfie", "image/jpeg"),
                                     ("document", "application/pdf")])
def test_valid_image(kind, mime):
    data = jpeg()
    s3 = FakeS3(data, "image/jpeg")
    result = process_job(event(data, kind=kind), s3, BUCKET)
    assert result["status"] == 200
    assert result["mime_type"] == mime
    assert s3.body.closed
    assert s3.reads == [{"Bucket": BUCKET, "Key": f"input/{JOB}"}]
    output = s3.writes[0]
    assert output["Key"] == f"output/{JOB}"
    assert output["Bucket"] == BUCKET
    assert output["ServerSideEncryption"] == "AES256"
    assert output["IfNoneMatch"] == "*"
    assert result["sha256"] == hashlib.sha256(output["Body"]).hexdigest()
    assert result["output_bytes"] == len(output["Body"])
    if kind == "selfie":
        with Image.open(BytesIO(output["Body"])) as image:
            assert image.size == (300, 300)
    else:
        assert len(PdfReader(BytesIO(output["Body"])).pages) == 1


def test_full_five_mib_input_and_large_output_transport(monkeypatch):
    import docfix.lambda_handler as module
    data = b"\xff\xd8\xff" + b"x" * (MAX_INPUT_BYTES - 3)
    output = b"x" * (8 * 1024 * 1024)
    monkeypatch.setattr(module, "process_document",
                        lambda value: ProcessedFile(output, "application/pdf", 1, 1))
    s3 = FakeS3(data, "image/jpeg")
    result = process_job(event(data), s3, BUCKET)
    assert result["status"] == 200
    assert result["input_bytes"] == MAX_INPUT_BYTES
    assert result["output_bytes"] == len(output)
    assert len(str(result)) < 1024


def test_pdf_exact_bytes():
    stream = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(595, 842)
    writer.write(stream)
    data = stream.getvalue()
    s3 = FakeS3(data, "application/pdf")
    result = process_job(event(data, "application/pdf"), s3, BUCKET)
    assert result["status"] == 200
    assert s3.writes[0]["Body"] == data


@pytest.mark.parametrize("change", [
    {"job_id": "../private"}, {"bucket": "other-bucket"},
    {"input_bytes": MAX_INPUT_BYTES + 1}, {"input_bytes": True},
    {"mime_type": []}, {"kind": "unknown"}, {"version": True},
    {"sha256": "not-a-digest"}, {"kind": "selfie", "mime_type": "application/pdf"},
])
def test_invalid_event_never_reads_storage(change):
    data = jpeg()
    s3 = FakeS3(data, "image/jpeg")
    assert process_job(event(data) | change, s3, BUCKET)["status"] == 400
    assert not s3.reads and not s3.writes


@pytest.mark.parametrize("change", [{"input_bytes": 1}, {"sha256": "0" * 64},
                                    {"mime_type": "image/png"}])
def test_integrity_failures(change):
    data = jpeg()
    s3 = FakeS3(data, "image/jpeg")
    assert process_job(event(data) | change, s3, BUCKET)["status"] == 422
    assert s3.body.closed and not s3.writes


def test_malformed_image():
    data = b"\xff\xd8\xffbad"
    s3 = FakeS3(data, "image/jpeg")
    assert process_job(event(data), s3, BUCKET)["status"] == 422
    assert not s3.writes


def test_storage_failure_is_sanitized(monkeypatch):
    data = jpeg()
    s3 = FakeS3(data, "image/jpeg")
    def fail(**kwargs):
        raise RuntimeError("private-data-marker")
    monkeypatch.setattr(s3, "put_object", fail)
    result = process_job(event(data), s3, BUCKET)
    assert result["status"] == 503
    assert "private-data-marker" not in str(result)


def test_no_configuration(monkeypatch):
    monkeypatch.delenv("DOCFIX_STAGE_BUCKET", raising=False)
    assert handler(event(jpeg()), None)["status"] == 500
