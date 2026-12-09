# Trusted caller integration

Keep application-specific authorization, persistence and database operations outside DocFix. Validate ownership and upload limits before staging. Do not forward identifying filenames or database credentials.

## Transport selection

Use either authenticated raw-binary HTTPS (see README) or [IAM invocation with private S3 staging](aws-lambda.md). Configure a trusted origin or function and bucket, bound input and response sizes, use overall deadlines, and verify response MIME, signatures, lengths and integrity. Compute stored metadata from actual returned bytes.

## Failure policy

Reject invalid input rather than storing unvalidated originals. Authentication and configuration errors require operator investigation; do not retry blindly. Bound concurrency and any retries. Use a new job ID for each Lambda attempt. A timeout can leave late output; attempt cleanup and rely on lifecycle expiration only as backup. Do not persist partial responses.

Keep an opt-in feature flag and a tested rollback path. Any local fallback must be explicitly designed and validated; it must not bypass input validation. Storage/database reconciliation remains the caller's responsibility.

## Compatibility

DocFix produces square JPEG portraits and single-page A4 PDFs from images. Existing unencrypted PDFs of 1–100 pages are validated and preserved exactly. Rejecting malformed or encrypted files is intentionally stricter than unconditional passthrough. Merging a signed PDF into another file does not preserve its signature validity.

Test representative synthetic documents, small text, QR codes, report merging, memory, concurrency, replacements, failure behavior and rollback. Never use personal data in CI or logs. Obtain authorization and review the provider's data-handling terms before sending real documents.
