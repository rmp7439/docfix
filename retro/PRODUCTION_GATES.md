# Production hardening and integration gates

## Implemented in this update
- Subprocess isolation and per-document wall-clock timeout, default 30 seconds.
- Linux address-space limit (1.5 GiB); not a Windows RAM cap or a sandbox.
- Metadata-only S3 inventory; extension-based classification and aggregates.
- Optional offline Tesseract OCR comparison helper, not yet wired into optimizer.
- Unit tests with fake inventory, worker timeout and mocked OCR results.

Run python -m pytest retro -v and a new synthetic benchmark. Measure worker
startup overhead and peak memory on the target compute. Do not infer Lambda
cost or capacity from laptop timings. Do not commit outputs, credentials,
virtualenvs, plans or original employee documents.

## Cloud protocol qualification (before real files)
Use a separate private synthetic test bucket, explicit approval and scoped
credentials. Verify list pagination, GET If-Match (including a deliberately
stale ETag), returned content type and metadata, byte hash, and error handling.
Check provider documentation and actual behavior for conditional PUT If-Match.
An SDK accepting an argument does not prove the endpoint enforces it.
Never test mutation on emp-docs. This branch intentionally has no cloud write
implementation. No credentials are required for the local suite.

## Required replacement state machine (design, not implementation)
Use an independent approved encrypted/versioned backup store with retention
and access policies; preserve originals where legally required. Record a
private durable journal keyed by opaque job ID with object path, version,
source hash, backup hash, candidate hash, content type, metadata, approval and
state. Journal states: discovered, candidate, reviewed, backup_verified,
write_pending, write_verified, rollback_pending, restored, conflict.
Persist intent before each mutation and reconcile on restart. Require human
review and client authorization. Freeze all writers during the operation or
prove conditional replacement is atomic; a read-then-write check alone is
not sufficient. Verify source and backup hashes immediately before write.
Read back the destination and verify exact hash, type, metadata and app access.
Rollback only against the exact candidate version; conflict must stop and
require review. Never delete originals to create temporary headroom.
Keep backups independent of the nearly full source bucket.

## OCR and identity document caveats
The optional OCR helper is not a production gate yet: Tesseract installation,
language packs, render resolution, OCR accuracy and fixture tests are pending.
A matching OCR result cannot prove every detail survived. Do not rewrite
signed PDFs or originals that the client must retain. Do not treat an
undecodable QR code as proof of absence. Start the real pilot in lossless mode
only, after authorization and an approved encrypted execution environment.

## Next gate
1. Pass local tests and synthetic benchmarks.
2. Verify provider behavior using synthetic storage.
3. Establish backup location, retention, costs, client approval and access.
4. Conduct an authorized lossless read-only sample; no production changes.
5. Implement and test the actual cloud journal/write/rollback adapter only
   after provider capabilities and maintenance-window requirements are known.
