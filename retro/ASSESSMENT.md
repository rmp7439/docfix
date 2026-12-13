# Offline feasibility assessment

This utility never authenticates to Supabase or Neon, never writes candidates,
and prints aggregate counts only. It is not a download tool. Use synthetic
fixtures until the client authorizes confidential document processing and
approves an encrypted, access-controlled, non-synced environment with parser
isolation, memory limits and a retention plan. Windows worker memory is not
capped by the existing bounded optimizer. Do not use production samples on
an ordinary unapproved laptop. Keep all exports and sample files outside Git.

Inputs: complete fresh storage and reference CSVs from the reconciliation
audit; sample directory; CSV manifest with object_path,relative_path columns.
The manifest must be derived from verified authorized downloads of exact
object keys, not guessed from filenames. Freeze sample files during the
assessment. The program checks exact paths, all reference sizes/MIME types,
file sizes and duplicate mappings, but cannot independently prove provenance
or enforce immutable storage. Excludes missing and orphan paths, unsupported
types and files above the existing size cap.

Example (synthetic data or approved environment only):
python retro/assess_sample.py --storage STORAGE.csv --references REFS.csv --sample-root SAMPLE_DIR --manifest MANIFEST.csv --authorized-offline-sample --allow-lossy

Default limit 30; explicit manifest determines sample selection. For meaningful
results select a documented random sample stratified by MIME and size band,
including small objects. Do not extrapolate a convenience sample. Lossless and
lossy-enabled runs are alternative estimates on identical source bytes, not
additive. Lossy review is not proof of legal/documentary suitability; human
review and OCR validation remain necessary. No production mutation authorized.

The 21 unmatched references and potential orphans remain unresolved; exclude
them and refresh inventories before any real assessment. Production backup,
database synchronization and write isolation are separate outstanding gates.
