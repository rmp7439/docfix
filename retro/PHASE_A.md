# Phase A assessment preparation
Offline deterministic selection by MIME and size band, with at least one object
per nonempty stratum and proportional count allocation. SHA-256 ranking with
fixed seed makes selection reproducible regardless of CSV row order.
Run sample_plan.py with fresh storage/reference CSVs, --manifest pointing to
a new private path, --private-metadata-workspace, --limit 30 --seed 42.
It emits private object paths only into the manifest; stdout is aggregate.
No downloads or cloud credentials. Existing output cannot be overwritten.
The assessor now reports sample bytes and savings per stratum. Errors remain
zero savings. For a rough ratio estimate within stratum use saved/sample bytes
times population bytes; this is not a guaranteed saving or confidence interval.
A 30-object pilot may be too small, especially for rare strata. Preserve
selection, investigate missing samples rather than replacing them conveniently.
Do not run on real samples until client approval, secure environment,
fresh inventory identity and parser isolation are established.
Windows BitLocker is not a parser sandbox. Use approved isolated compute,
deny network, cap memory and CPU, mount only authorized input read-only.
No production mutation adapter or cloud downloader is included.
