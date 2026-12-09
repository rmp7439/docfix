# Integration contract and release gates

This document is a proposal; no onboarding repositories are modified.

## Backend adapter

Keep the existing DocumentProcessorService method signatures and response objects:
- processSelfie: { buffer, mimeType: "image/jpeg", size: buffer.length }
- generateStandardizedPdf: { buffer, mimeType: "application/pdf", size: buffer.length, extension: "pdf" }

Send the original validated upload bytes over HTTPS to POST /v1/process/selfie or /v1/process/document.
Set Content-Type to the verified media type and Authorization to Bearer plus the secret.
Do not forward employee identifiers, original filenames or Supabase/Neon credentials.
Use a configured, allowlisted service origin, disable redirects, bound response bytes to 10 MiB and use an overall deadline (initial proposal: 25 seconds).
Check status, expected MIME, file signature, response size and decode/parse the returned file before accepting.
Compute metadata from the actual returned buffer, never trust remote length headers alone.
Keep existing storage paths and database schema.

## Failure policy

- Invalid input (400/413/415/422): reject; never bypass validation by automatically storing the original.
- Authentication/configuration failures (401/403/404): alert operator; do not retry blindly.
- Busy, timeout, network failure, or 5xx: at most one bounded retry when time allows.
- After transient failure, use the existing validated local processing path only if explicitly enabled, storage headroom is sufficient and local resource limits permit it. Otherwise return a retryable error.
- Never persist a partial response, HTML error page or unvalidated original.
- Resolve employee/update authorization before upload and handle database/storage reconciliation separately.
- Keep a feature flag that defaults to disabled. Rollback means disabling remote processing, not moving existing objects.

## Compatibility checks

The existing backend uses 5 MiB Multer memory uploads, Sharp square JPEG output, PDFKit A4 output, and pdf-lib to merge stored PDFs. DocFix accepts the same MIME types for documents, but rejects encrypted, malformed, oversized-dimension and over-100-page PDFs; the selfie endpoint does not accept PDFs. This is intentionally stricter and requires explicit policy approval.
Validate synthetic output with the backend's pdf-lib version, including merging and download/report use. A signed PDF is preserved at ingestion; merging it into another PDF does not preserve the original signature validity.
Test normal onboarding, replacement, updates, failure/rollback and capacity checks before enabling the flag.

## Cloud release gates

Initial candidate: Cloud Run, 1 vCPU, 1 GiB, concurrency 1, min 0, max 2. Verify regional availability, commercial terms, data handling and billing before creating resources. Use a managed secret, HTTPS, and a restricted service identity where possible. If external Render invocation requires a public ingress, the application bearer check is essential; use IAM invocation as an additional gate where feasible. Public ingress is not public authorization.
Set platform deadline and resource ceilings. The in-process upload deadline does not kill native processing; do not assume a client timeout cancels server work.
No document bodies, bearer tokens or signed URLs in logs. Configure alerts for errors, latency, capacity and costs. No employee data in smoke tests.
Measure Linux/container memory for worst-case JPEG, PNG and PDF and validate representative readability, QR codes and signatures. Confirm CI and review dependency licenses and vulnerability scan results. No deployment or onboarding integration until explicitly approved.
