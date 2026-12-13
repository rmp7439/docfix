# DocFix Retro — isolated candidate-generation prototype

This folder is independent of production DocFix. No runtime dependency, API,
Lambda handler or deployment changes. No cloud writes, replacements or deletes
are implemented. Do not merge or deploy before testing.

## Setup (separate environment)

From the repository root, use Python 3.13 and a fresh virtual environment:
```
python -m venv .retro-venv
# Activate the environment for your platform.
python -m pip install -r retro/requirements.txt
python -m pytest retro -q
python retro/batch.py --local samples --output retro-run-01 --min-bytes 1
```

Use synthetic files first. Output directory must not exist and must be outside
the input tree. A run produces candidate files and a JSONL manifest, never edits
the source. Default mode attempts only PDF lossless optimization. Explicit
`--allow-lossy` enables JPEG and narrow embedded JPEG recompression. Neither
mode establishes legal equivalence; all candidates require review. PDF text and
render comparisons at two scales are screening checks, not OCR/QR verification.
Signed, interactive, annotated, encrypted, active and other detected protected
PDFs are excluded; detection is conservative but not a guarantee.

## Optional authorized cloud dry run

Only after client authorization, on an approved encrypted compute/storage
environment, supply narrowly scoped read-only S3 credentials via environment:
RETRO_S3_ENDPOINT, RETRO_S3_REGION, RETRO_S3_ACCESS_KEY, RETRO_S3_SECRET_KEY.
Do not put credentials or outputs in Git. Supabase S3 compatibility and
IfMatch support must be tested on synthetic objects first. Do not use a broad
service-role credential merely to run this prototype.

```
python retro/batch.py --bucket emp-docs --output /approved/encrypted/run01 --limit 10 --authorized-read
```

This downloads private files to the authorized execution environment and writes
candidate bytes there; it is not metadata-only. Do not run on personal devices
without approval. Use an encrypted directory with restrictive ACLs (Windows
requires separate ACL configuration). Object keys are hashed in the manifest.
Do not share manifests publicly. Delete temporary candidates according to
approved retention policy. Account for source egress and request costs.

## Before production replacement (not implemented)

1. Obtain client approval and establish which original documents must be retained.
2. Benchmark representative synthetic scanned PDFs, digital PDFs, QR/text and
   signature fixtures. Independently verify QR/OCR readability and quality.
3. Verify candidate and backup hashes, exact object keys, MIME, metadata and DB
   references; retain immutable originals in independent authorized storage.
4. Use a write pause or reliable conditional write support; never overwrite a
   concurrently changed object. Verify each replacement with a fresh read.
5. Maintain an encrypted journal with object key, original/backup/candidate hashes,
   version/ETag, approval, state and timestamps. Make recovery idempotent.
6. Rollback must compare the current candidate hash before restoring the original.
   Never restore over newer employee uploads. Exercise rollback on synthetic data.
7. Confirm actual cloud costs, memory and runtime; keep live Lambda independent.

No automatic production replacement, backup or rollback is shipped in this
prototype. No claims of measured savings or production readiness.

## Safety update

Lossy candidates now also require matching decoded barcode payloads and local
tile error thresholds at embedded-image resolution and rendered page scales.
This is not OCR, and cannot prove that an originally undecodable code survives.
All candidates still require human review. QR payloads are never logged.

Run the expanded tests and reproducible synthetic benchmark:
```
python -m pip install -r retro/requirements.txt
python -m pytest retro -v
python retro/benchmark.py --output retro-safety-benchmark-01
```

recovery.py implements a local fixture-only backup/replace/restore rehearsal
with hash-checked approval, stale-content detection and idempotent recovery.
It requires exclusive access; it is not atomic CAS against external writers.
No cloud mutation is implemented. Backups are not encrypted by this module:
use an approved encrypted volume and restrictive ACLs for any authorized data.
The test signature fixture is a marker, not a real cryptographic signature.
Actual OCR checks, provider-specific conditional writes, encrypted durable
journaling, independent backup storage and live resource measurements remain
production gates. Never commit generated artifacts or real employee data.
