# Read-only cross-system metadata audit

Run audit_supabase.sql in the Supabase SQL Editor and audit_neon.sql in the
Neon SQL Editor against the actual production database and branch. Export
complete results as CSV, checking for UI row limits. Keep both files in a
private approved directory OUTSIDE the repository and synced folders.
Object paths may contain employee names. Do not share raw exports or commit
them. Obtain authorization to handle this metadata locally.

Run the two queries close together during a quiet period; this is not an
atomic cross-system snapshot. Run again to validate apparent anomalies.
Compare total row counts and sizes to independent aggregate queries.

python retro/reconcile.py --storage PATH_TO_STORAGE_CSV --references PATH_TO_NEON_CSV

The program prints only aggregate counts and bytes. It accounts for all
three known schema reference types, including every update-document status.
Shared paths are counted once for physical storage, and separately as reference
rows. Unreferenced objects are potential orphans only; historical retention,
pending uploads, other systems and snapshots must be investigated before
any deletion. No cloud writes, database updates or deletes are implemented.
