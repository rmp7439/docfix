# Synthetic cloud rehearsal only

The only writable target in cloud_rehearsal.py is docfix-retro-test/sample_1.pdf.
Never use real documents here. Keep test bucket exclusive during the entire
rehearsal. The tool takes a local backup, records SHA-256 and metadata, and
requires exact candidate hash approval. Local backup is independent of Supabase,
but not encrypted by this script. Keep workspace private and out of Git.

Supabase documents conditional GET/HEAD, not conditional destination PUT.
The tool sends a stale If-Match PUT containing identical current bytes and
requires HTTP 412 before proceeding. An accepted stale request may update
metadata/timestamps even though bytes are unchanged; stop if this occurs.
A successful probe is not proof of atomic compare-and-swap under concurrency.
Never use this tool in production. No production adapter is provided.

First run local tests. Then, with current read-only access, run:
```
python retro/cloud_rehearsal.py prepare --workspace retro-cloud-rehearsal-01 --exclusive-synthetic-test
```
This requires sample_1.pdf to be the uploaded wrapped fixture. Inspect the
candidate and backup locally. Do not grant any write permissions until this
step succeeds. A later narrowly scoped policy must permit only UPDATE of the
exact synthetic object (and INSERT only if the provider requires it, with
the same exact scope); no delete policy. Revoke temporary write permission
after rehearsal. Do not run apply/rollback before explicit approval.

The journal persists intent and outcome, but does not guarantee crash
durability of directory entries or independent immutable backups.
OCR integration, production retention, maintenance window and an authorized
real-data pilot remain outstanding.
