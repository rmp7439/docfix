# DocFix

Private, stateless document processing for the employee onboarding system.

## Supported operations

- JPEG/PNG selfies: orientation correction, square crop, no upscaling, maximum 1024 pixels, JPEG quality 90; already compliant square JPEGs may be preserved when savings are marginal.
- JPEG/PNG documents: fit to A4, direct image embedding, conservative 2000 pixel / quality 90 candidate, preserve the baseline if savings are under 5% or already under 250 KB.
- Existing PDFs: structural validation and exact-byte passthrough; no destructive PDF rewriting.

The image input limit is 5 MiB and 30 megapixels, with a maximum side of 12000 pixels. Existing PDFs must be unencrypted, structurally readable and contain 1–100 pages. These are initial operational limits, not final production policy. Image-to-PDF conversion necessarily adds container overhead. Output size can exceed the incoming file when required to preserve format or quality. JPEG embedding removes common metadata segments; ICC color profiles and existing PDF metadata may remain. This is not a redaction service. Structural checks are not malware scanning or guarantees of readability.

## Local setup

Python 3.13:

```powershell
python -m pip install -c constraints-runtime.txt -e ".[dev]"
python -m pytest -q
python benchmarks/processor_benchmark.py
```

Generate a random development token, set it in the current shell, and run the API:

```powershell
$env:DOCFIX_API_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(48))"
python -m uvicorn docfix.api:create_app --factory --host 127.0.0.1 --port 8080 --no-access-log
```

Never commit tokens. Use a managed secret and HTTPS in deployment.

## API contract

GET /health returns a simple readiness response.
POST /v1/process/selfie accepts image/jpeg or image/png.
POST /v1/process/document accepts image/jpeg, image/png or application/pdf.

POST requests use Authorization: Bearer <token>, a matching Content-Type, and the raw binary body (not multipart or base64). Responses contain raw JPEG or PDF bytes, Content-Type, X-Input-Bytes, X-Output-Bytes, X-Image-Width and X-Image-Height (0 for existing PDFs). The service does not receive employee IDs or storage credentials.

Expected errors: 400 invalid/empty request, 401 unauthorized, 404 unknown operation, 408 upload timeout, 413 oversized request, 415 unsupported or mismatched media type, 422 invalid file, 503 busy. Request body reading is limited to 15 seconds; output is capped at 10 MiB. Native processing is not forcibly interrupted by this body timeout. Do not retry invalid input. Limit retries on transient failures and apply request deadlines. Never log document bodies, bearer credentials or signed storage URLs.

## Deployment candidate

The Dockerfile targets Cloud Run or another compatible container host. Start with one worker and service concurrency 1; benchmark memory, cold starts and latency before selecting limits. Configure an authenticated HTTPS service, bounded scaling, request timeouts and a managed secret. Do not expose a public compression endpoint. AWS Lambda would require a separate binary transport adapter and payload-limit evaluation. No cloud resources are provisioned by this repository.

## Privacy and release gates

No intentional persistent storage of request bodies or external compression API. Existing PDF metadata and JPEG color profiles may be retained. Keep private samples, generated outputs and a.txt out of Git. The existing onboarding services are independent and must not be changed until integration is approved.

Feasibility experiments are retained in benchmarks/. Two real photographs were visually reviewed during feasibility; this is not comprehensive production validation. Before deployment, test representative QR codes, small text, signatures, malformed files, memory under load, production format compatibility and fallback behavior. Confirm the provider's region, costs and security requirements. Never use actual employee records in CI.

Runtime dependency versions are constrained to the versions observed in successful Linux CI. CI runs a vulnerability audit against those versions and reports installed package license metadata. Constraints are not a hash-verified lockfile; license metadata is an inventory, not legal approval or a guarantee of security. Review changes and advisories before updating versions.
