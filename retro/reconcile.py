"""Offline read-only reconciliation of separately exported CSV inventories.

Prints aggregates only; never prints object keys, identities or raw rows.
No cloud access. No deletion decisions. Snapshots can differ in time.
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

def rows(path, required):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader=csv.DictReader(stream)
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("CSV missing required columns")
        for row in reader:
            if None in row or any(row[k] is None for k in required):
                raise ValueError("malformed CSV row")
            yield row

def size(value):
    if value is None or value.strip().lower() in ("","null"):
        return None
    if not value.isascii() or not value.isdecimal():
        raise ValueError("noninteger or negative size")
    return int(value)

def key(value):
    if not value or not value.strip() or value.strip().lower()=="null":
        raise ValueError("empty object path")
    # Do not normalize or decode: storage keys are exact strings.
    return value

def reconcile(storage, refs):
    objects={}
    for row in storage:
        path=key(row["object_path"])
        if path in objects:
            raise ValueError("duplicate storage path")
        objects[path]=(size(row["size_bytes"]),row["mime_type"] or None)
    links=defaultdict(list)
    types=Counter()
    for row in refs:
        path=key(row["object_path"])
        kind=row["reference_type"]
        if kind not in {"employee_selfie","document","update_document"}:
            raise ValueError("unexpected reference type")
        links[path].append((size(row["recorded_size"]),row["recorded_mime"] or None))
        types[kind]+=1
    present=set(objects)&set(links)
    orphan=set(objects)-set(links)
    missing=set(links)-set(objects)
    shared={p for p in present if len(links[p])>1}
    def group(paths):
        return {"objects":len(paths),
                "known_bytes":sum(objects[p][0] or 0 for p in paths),
                "unknown_sizes":sum(objects[p][0] is None for p in paths)}
    size_bad=set()
    mime_bad=set()
    bad_refs=unknown_ref_size=unknown_ref_mime=0
    for p in present:
        actual, mime=objects[p]
        for recorded, recorded_mime in links[p]:
            if recorded is None:
                unknown_ref_size+=1
            elif actual is not None and actual!=recorded:
                size_bad.add(p)
                bad_refs+=1
            if recorded_mime is None:
                unknown_ref_mime+=1
            elif mime is not None and mime.lower()!=recorded_mime.lower():
                mime_bad.add(p)
    return {"storage":group(set(objects)),
            "reference_rows":sum(types.values()),"reference_types":dict(types),
            "unique_referenced_paths":len(links),
            "referenced_storage":group(present),
            "potential_orphans":group(orphan),
            "missing_storage_paths":len(missing),
            "missing_reference_rows":sum(len(links[p]) for p in missing),
            "shared_referenced_objects":group(shared),
            "size_mismatch_objects":len(size_bad),
            "size_mismatch_reference_rows":bad_refs,
            "mime_mismatch_objects":len(mime_bad),
            "unknown_recorded_sizes_on_present_objects":unknown_ref_size,
            "unknown_recorded_mime_on_present_objects":unknown_ref_mime,
            "warning":"Separate snapshots; potential orphans are not deletion approvals."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--storage",required=True)
    p.add_argument("--references",required=True)
    a=p.parse_args()
    storage=rows(a.storage,{"object_path","size_bytes","mime_type"})
    refs=rows(a.references,{"object_path","reference_type","recorded_size","recorded_mime"})
    try:
        report=reconcile(storage,refs)
    except (ValueError, OSError, csv.Error):
        raise SystemExit("Audit failed: check CSV headers, encoding, completeness and field values.") from None
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    main()
