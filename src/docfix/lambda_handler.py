"""IAM-invoked Lambda transport. Only opaque job metadata crosses Invoke.

The trusted caller stages input and retrieves output from a private S3 bucket.
No arbitrary URLs, bucket names, object keys, credentials or employee IDs are
accepted from invocation events. The caller owns cleanup of both objects.
"""
import hashlib
import hmac
import os
import re

from .processors.selfie import MAX_INPUT_BYTES, process_selfie
from .processors.document import process_document
from .processors.pdf import process_pdf

MAX_OUTPUT_BYTES = 10 * 1024 * 1024
SIGNATURES = {
    "image/jpeg": b"\xff\xd8\xff",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "application/pdf": b"%PDF-",
}
FIELDS = {"version", "job_id", "kind", "mime_type", "input_bytes", "sha256"}


def _error(status, code):
    return {"version": 1, "status": status, "error": code}


def _valid_event(event):
    if not isinstance(event, dict) or set(event) != FIELDS:
        return False
    job = event["job_id"]
    digest = event["sha256"]
    kind = event["kind"]
    mime = event["mime_type"]
    return (
        type(event["version"]) is int and event["version"] == 1
        and isinstance(job, str) and re.fullmatch(r"[0-9a-f]{32}", job) is not None
        and isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) is not None
        and isinstance(kind, str) and kind in ("selfie", "document")
        and isinstance(mime, str) and mime in SIGNATURES
        and not (kind == "selfie" and mime == "application/pdf")
        and type(event["input_bytes"]) is int
        and 0 < event["input_bytes"] <= MAX_INPUT_BYTES
    )


def process_job(event, s3, bucket):
    """Process one staged input; storage errors never expose underlying data."""
    if not _valid_event(event):
        return _error(400, "invalid_event")
    job = event["job_id"]
    mime = event["mime_type"]
    size = event["input_bytes"]
    try:
        response = s3.get_object(Bucket=bucket, Key=f"input/{job}")
        body = response["Body"]
        try:
            if response["ContentLength"] != size:
                return _error(422, "input_size_mismatch")
            if response.get("ContentType") != mime:
                return _error(422, "input_type_mismatch")
            data = body.read(size + 1)
        finally:
            body.close()
    except Exception:
        return _error(503, "input_unavailable")
    if len(data) != size or not hmac.compare_digest(
        hashlib.sha256(data).hexdigest(), event["sha256"]
    ):
        return _error(422, "input_integrity_failure")
    if not data.startswith(SIGNATURES[mime]):
        return _error(422, "invalid_signature")

    try:
        operation = (process_selfie if event["kind"] == "selfie" else
                     process_pdf if mime == "application/pdf" else process_document)
        result = operation(data)
    except ValueError:
        return _error(422, "invalid_file")
    except Exception:
        return _error(500, "processing_failed")
    if not 0 < result.size <= MAX_OUTPUT_BYTES:
        return _error(422, "output_size_limit")
    digest = hashlib.sha256(result.data).hexdigest()
    try:
        s3.put_object(Bucket=bucket, Key=f"output/{job}",
                      Body=result.data, ContentType=result.mime_type,
                      ServerSideEncryption="AES256", IfNoneMatch="*")
    except Exception:
        return _error(503, "output_unavailable")
    return {
        "version": 1, "status": 200, "job_id": job,
        "mime_type": result.mime_type, "input_bytes": size,
        "output_bytes": result.size, "sha256": digest,
        "width": result.width, "height": result.height,
    }


def handler(event, context):
    # boto3 is supplied by the AWS Python managed runtime. Import lazily so
    # the HTTP service and local unit tests do not require AWS dependencies.
    if not _valid_event(event):
        return _error(400, "invalid_event")
    bucket = os.environ.get("DOCFIX_STAGE_BUCKET")
    if not bucket:
        return _error(500, "configuration_error")
    try:
        import boto3
        from botocore.config import Config
        s3 = boto3.client("s3", config=Config(
            connect_timeout=3, read_timeout=5,
            retries={"total_max_attempts": 1}))
    except Exception:
        return _error(500, "configuration_error")
    return process_job(event, s3, bucket)
