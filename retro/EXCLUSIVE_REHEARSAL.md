# Exclusive synthetic rehearsal

This is not a production replacement adapter or a distributed lock.
Supabase accepted a deliberately stale If-Match on PutObject; do not use
conditional PUT as CAS on the tested endpoint.

Use only the known synthetic sample_1.pdf in docfix-retro-test, with a NEW
workspace because the previous probe changed its ETag. Ensure no other writer
(including privileged users or scripts) can touch this test object. The local
lock only prevents simultaneous commands against the same workspace; it
does not prove remote exclusivity. No production permissions are needed.

Prepare and verify with read-only policies. Grant narrowly scoped synthetic
INSERT and UPDATE only after review. Apply using the new candidate hash;
verify and rollback, then revoke both write policies. A pending journal
requires read-only verify and explicit reconcile; never automatically retry.
If a process crashes leaving exclusive.lock, stop and confirm no process
is active before manually clearing it. Unknown bytes or metadata conflict
requires investigation. Keep original and journal. Do not commit workspaces.

The 21 unmatched production references and 21 potential orphans remain
unresolved despite a successful merged download. Exclude them from all
production operations. No production replacement until the storage
environment, write isolation, database metadata synchronization, approved
independent backups and authorization are verified.
