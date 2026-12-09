"""Stateless, authenticated raw-binary HTTP interface for DocFix."""
import asyncio
import os
import secrets

from fastapi import FastAPI, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from .processors.selfie import MAX_INPUT_BYTES, process_selfie
from .processors.document import process_document
from .processors.pdf import process_pdf

SIGNATURES = {
    "image/jpeg": b"\xff\xd8\xff",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "application/pdf": b"%PDF-",
}
BODY_TIMEOUT_SECONDS = 15
MAX_OUTPUT_BYTES = 10 * 1024 * 1024
NO_STORE = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


def create_app(token: str | None = None, concurrency: int = 1) -> FastAPI:
    """Fail closed if the shared service credential is not configured."""
    token = token if token is not None else os.environ.get("DOCFIX_API_TOKEN", "")
    if len(token) < 32 or not token.isascii() or not token.isprintable() or any(
        c.isspace() for c in token
    ):
        raise RuntimeError("DOCFIX_API_TOKEN must be a printable ASCII token of 32+ characters")
    if not 1 <= concurrency <= 4:
        raise ValueError("Concurrency must be between 1 and 4")
    expected = ("Bearer " + token).encode()
    slots = asyncio.Semaphore(concurrency)
    app = FastAPI(title="DocFix", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def no_cache(request: Request, call_next):
        response = await call_next(request)
        response.headers.update(NO_STORE)
        return response

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.post("/v1/process/{kind}")
    async def process(kind: str, request: Request):
        auth = request.headers.get("authorization", "").encode()
        if not secrets.compare_digest(auth, expected):
            raise HTTPException(401, "Unauthorized", headers={"WWW-Authenticate": "Bearer"})
        if kind not in {"selfie", "document"}:
            raise HTTPException(404, "Unknown processing kind")
        media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if media_type not in SIGNATURES or (kind == "selfie" and media_type == "application/pdf"):
            raise HTTPException(415, "Unsupported media type")
        declared = request.headers.get("content-length")
        if declared is not None:
            try:
                length = int(declared)
            except ValueError:
                raise HTTPException(400, "Invalid content length") from None
            if length <= 0:
                raise HTTPException(400, "Empty request")
            if length > MAX_INPUT_BYTES:
                raise HTTPException(413, "Input exceeds 5 MiB")
        if slots.locked():
            raise HTTPException(503, "Processor busy", headers={"Retry-After": "2"})

        async with slots:
            body = bytearray()
            try:
                async with asyncio.timeout(BODY_TIMEOUT_SECONDS):
                    async for chunk in request.stream():
                        if len(chunk) > MAX_INPUT_BYTES - len(body):
                            raise HTTPException(413, "Input exceeds 5 MiB")
                        body.extend(chunk)
            except TimeoutError:
                raise HTTPException(408, "Upload timed out") from None
            if declared is not None and len(body) != length:
                raise HTTPException(400, "Content length mismatch")
            if not body:
                raise HTTPException(400, "Empty request")
            if not body.startswith(SIGNATURES[media_type]):
                raise HTTPException(415, "File signature does not match media type")
            operation = (process_selfie if kind == "selfie" else
                         process_pdf if media_type == "application/pdf" else
                         process_document)
            try:
                result = await run_in_threadpool(operation, bytes(body))
            except ValueError:
                raise HTTPException(422, "File cannot be processed safely") from None
            except Exception:
                # Do not expose parser exceptions or uploaded content.
                raise HTTPException(500, "Processing failed") from None
            if result.size > MAX_OUTPUT_BYTES:
                raise HTTPException(422, "Processed output exceeds limit")
            return Response(result.data, media_type=result.mime_type, headers={
                **NO_STORE,
                "X-Input-Bytes": str(len(body)),
                "X-Output-Bytes": str(result.size),
                "X-Image-Width": str(result.width),
                "X-Image-Height": str(result.height),
                "Content-Disposition": "attachment",
            })

    return app
