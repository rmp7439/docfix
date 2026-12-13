"""Read-only source / separate candidate directory. No cloud mutation methods."""
import argparse
import json
import os
import time
from collections import Counter
from pathlib import Path
from optimizer import sha256, MAX_BYTES
from bounded import bounded_optimize, ProcessingTimeout

def write_new(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)

def local_items(root):
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        mime = {".pdf":"application/pdf", ".jpg":"image/jpeg", ".jpeg":"image/jpeg"}.get(path.suffix.lower())
        if mime:
            yield str(path.relative_to(root)), mime, path.stat().st_size, lambda p=path: p.open("rb").read(MAX_BYTES+1)

def s3_items(bucket, prefix):
    import boto3
    from botocore.config import Config
    endpoint = os.environ["RETRO_S3_ENDPOINT"]
    if not endpoint.startswith("https://"):
        raise ValueError("HTTPS required")
    s3 = boto3.client("s3", endpoint_url=endpoint,
                      region_name=os.environ["RETRO_S3_REGION"],
                      aws_access_key_id=os.environ["RETRO_S3_ACCESS_KEY"],
                      aws_secret_access_key=os.environ["RETRO_S3_SECRET_KEY"],
                      config=Config(connect_timeout=5, read_timeout=20,
                                    retries={"total_max_attempts": 2},
                                    s3={"addressing_style":"path"}))
    def read(key, etag):
        res = s3.get_object(Bucket=bucket, Key=key, IfMatch=etag)
        try:
            return res["Body"].read(MAX_BYTES+1)
        finally:
            res["Body"].close()
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            mime = {".pdf":"application/pdf", ".jpg":"image/jpeg", ".jpeg":"image/jpeg"}.get(Path(key).suffix.lower())
            if mime:
                yield key, mime, obj["Size"], lambda k=key,e=obj["ETag"]: read(k,e)

def run(args):
    out = Path(args.output).resolve()
    if args.local:
        root = Path(args.local).resolve()
        if not root.is_dir() or out == root or root in out.parents or out in root.parents:
            raise ValueError("source and output must be separate directories")
        items = local_items(root)
    else:
        items = s3_items(args.bucket, args.prefix)
    if not 1 <= args.limit <= 1000 or not 1 <= args.min_bytes <= MAX_BYTES:
        raise ValueError("invalid limits")
    if args.bucket and not args.authorized_read:
        raise ValueError("cloud reads require explicit authorized-read flag")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    count = 0
    started = time.perf_counter()
    reasons = Counter()
    totals = {"processed":0,"candidate_count":0,"input_bytes":0,"candidate_bytes_saved":0}
    with (out/"manifest.jsonl").open("x", encoding="utf-8") as report:
        for key, mime, size, read in items:
            if size < args.min_bytes or size > MAX_BYTES:
                continue
            if count >= args.limit:
                break
            count += 1
            # Hash path to avoid exposing employee identifiers in the report.
            item_id = sha256(key.encode())
            try:
                data = read()
                if len(data) != size:
                    raise ValueError("source_changed")
                result = bounded_optimize(data, mime, args.allow_lossy, getattr(args, 'timeout', 30))
                row = {"id":item_id,"mime":mime,"input_bytes":len(data),
                       "input_sha256":sha256(data),"output_bytes":len(result.data),
                       "status":result.status,"reason":result.reason}
                totals["input_bytes"] += len(data)
                if result.status == "candidate":
                    name = item_id + (".pdf" if mime=="application/pdf" else ".jpg")
                    write_new(out/name, result.data)
                    row.update(candidate=name, output_sha256=sha256(result.data))
                    totals["candidate_count"] += 1
                    totals["candidate_bytes_saved"] += len(data)-len(result.data)
            except ProcessingTimeout:
                row = {"id":item_id,"status":"error","reason":"processing_timeout"}
            except Exception:
                row = {"id":item_id,"status":"error","reason":"read_or_write_failed"}
            reasons[row.get("reason", "unknown")] += 1
            report.write(json.dumps(row)+"\n")
            report.flush()
            totals["processed"] += 1
    totals["reasons"] = dict(reasons)
    totals["elapsed_seconds"] = round(time.perf_counter()-started, 3)
    totals["savings_percent"] = round(100*totals["candidate_bytes_saved"]/max(1,totals["input_bytes"]), 2)
    print(json.dumps(totals, indent=2))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--local")
    group.add_argument("--bucket")
    parser.add_argument("--prefix", default="")
    parser.add_argument("--output", required=True)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--min-bytes", type=int, default=1000000)
    parser.add_argument("--timeout", type=int, choices=range(1,121), default=30)
    parser.add_argument("--allow-lossy", action="store_true")
    parser.add_argument("--authorized-read", action="store_true")
    run(parser.parse_args())

if __name__ == "__main__":
    main()
