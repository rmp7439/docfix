# DocFix

A privacy-conscious, stateless Python document-processing engine for reducing image storage overhead while retaining useful document quality. Supports authenticated HTTP and IAM-invoked AWS Lambda transports.

## What it does

| Input | Output | Policy |
|---|---|---|
| JPEG / PNG portrait | JPEG | Centered square crop, orientation correction, maximum 1024 px, quality 90; no upscaling |
| JPEG / PNG document | Single A4 PDF | Direct JPEG embedding; 2000 px target, quality 90, conservative baseline fallback |
| Existing PDF | Original PDF | Structural checks and exact-byte preservation; no PDF compression |

Small documents (baseline at most 250,000 bytes) and candidates saving less than 5% retain the baseline. The document dimension target is soft when preserving quality. A PDF container can increase the size of a small input image.

## Architecture

```mermaid
flowchart LR
    C[Trusted caller] --> H[Authenticated HTTP]
    H --> P[In-memory processors]
    C --> S[Private temporary S3]
    C -->|IAM Invoke: metadata| L[AWS Lambda]
    S --> L
    L --> P
    P -->|JPEG or PDF| H
    P -->|Processed bytes| L
    L --> S
    S -->|Verified output and cleanup| C
```

The core has no application database or permanent document storage dependency. The Lambda adapter uses opaque job IDs, bounded byte counts, SHA-256 integrity checks and private encrypted staging. The caller retrieves the result and attempts cleanup of both temporary objects; lifecycle expiration is a backup, not an immediate deletion guarantee.

## Quick start

Use Python 3.13 in a virtual environment.

```sh
python -m pip install -c constraints-runtime.txt -e ".[dev]"
python -m pytest -q
python benchmarks/processor_benchmark.py
```

Use the Python API directly:

```python
from pathlib import Path
from docfix.processors.document import process_document

result = process_document(Path("example.jpg").read_bytes())
Path("example.pdf").write_bytes(result.data)
print(result.size, result.mime_type)
```

Or start a local authenticated HTTP service (PowerShell):

```powershell
$env:DOCFIX_API_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(48))"
python -m uvicorn docfix.api:create_app --factory --host 127.0.0.1 --port 8080 --no-access-log
```

Never commit credentials. Use HTTPS and a managed secret for remote access.

## HTTP API

| Method and path | Request |
|---|---|
| GET /health | Readiness check |
| POST /v1/process/selfie | JPEG or PNG bytes |
| POST /v1/process/document | JPEG, PNG or PDF bytes |

POST requires Authorization: Bearer plus the configured token, a matching Content-Type, and a raw binary body (not multipart or base64). Responses contain raw bytes, Content-Type, X-Input-Bytes, X-Output-Bytes, X-Image-Width and X-Image-Height (zero for PDF passthrough).

The service rejects unsupported media, invalid files, oversized requests, and busy requests. The upload deadline is 15 seconds; native processing is not forcibly interrupted by that deadline. Configure platform deadlines and bounded concurrency.

## Deployment

- [AWS Lambda transport and SAM template](docs/aws-lambda.md): private S3 staging and IAM invocation, no public Function URL.
- [Integration contract](docs/integration.md): caller validation, cleanup, failure handling and rollback.
- Docker: build with `docker build -t docfix .`, supply a secret at runtime, and start with one worker and bounded concurrency.

The infrastructure template is optional. Review permissions, region, capacity, costs and data-handling requirements before deploying. This repository does not provision resources on its own.

## Benchmarks and validation

See [benchmark methodology](benchmarks/README.md). The development feasibility study evaluated 188 configurations. A synthetic near-limit JPEG in a live Lambda test went from 4,829,811 bytes to 1,139,519 bytes (76.41% smaller), with approximately 2.26 s execution and 285 MB reported peak memory at 1024 MB configured memory. This is a single workload, not a throughput or universal compression guarantee.

CI runs unit tests, PDF interoperability checks, synthetic performance tests, dependency inventory and vulnerability checks, container smoke tests and Lambda package validation. Results are workload- and platform-specific.

## Safety and limitations

- Inputs are limited to 5 MiB; images to 30 megapixels and 12,000 pixels per side; PDFs to 1–100 unencrypted pages with bounded page dimensions. Transport output limit is 10 MiB.
- Existing PDFs retain all original content and metadata, including potentially unsafe active content. Structural validation is not malware scanning or redaction.
- JPEG processing strips common metadata but may preserve color-related markers. Verify readability, QR codes and signatures for your own use cases.
- Use only synthetic or explicitly authorized samples. Keep private files and generated outputs outside Git.
- Runtime constraints record tested versions, not a hash-verified lockfile. Review dependency advisories and native libraries before deployment.

See [SECURITY.md](SECURITY.md) for reporting guidance.

## License

DocFix is available under the [MIT License](LICENSE). Third-party dependencies retain their respective licenses.
