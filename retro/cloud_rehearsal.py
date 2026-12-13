"""Synthetic-only cloud replacement rehearsal. Never operates on emp-docs."""
import argparse
import json
import os
from pathlib import Path
from botocore.exceptions import ClientError, BotoCoreError
from optimizer import sha256, MAX_BYTES
from bounded import bounded_optimize
from test_session import TEST_BUCKET, test_client

# Only the known synthetic ASCII85 fixture is writable by this utility.
KEY = "sample_1.pdf"
HEADERS = ("ContentType","CacheControl","ContentDisposition",
           "ContentEncoding","ContentLanguage","Expires","Metadata")

def read(client):
    h=client.head_object(Bucket=TEST_BUCKET,Key=KEY)
    etag=h.get("ETag")
    if not etag or not 0<h["ContentLength"]<=MAX_BYTES:
        raise ValueError("missing version or invalid size")
    r=client.get_object(Bucket=TEST_BUCKET,Key=KEY,IfMatch=etag)
    try:
        data=r["Body"].read(MAX_BYTES+1)
    finally:
        r["Body"].close()
    if (r.get("ETag")!=etag or len(data)!=h["ContentLength"]
            or r.get("ContentType")!="application/pdf"
            or not data.startswith(b"%PDF-")):
        raise ValueError("object changed or unexpected type")
    meta={k:r[k] for k in HEADERS if k in r}
    if "Expires" in meta:
        # Avoid silently losing expiry semantics in the rehearsal.
        raise ValueError("expiry metadata unsupported")
    return data,etag,meta

def new_file(path,data):
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())

def event(root,state,**fields):
    with (root/"journal.jsonl").open("a",encoding="utf-8") as f:
        f.write(json.dumps(dict(state=state,**fields))+"\n")
        f.flush()
        os.fsync(f.fileno())

def prepare(client,root):
    original,etag,meta=read(client)
    result=bounded_optimize(original,"application/pdf",False)
    if result.status!="candidate" or result.reason!="lossless_review":
        raise ValueError("no lossless candidate")
    root.mkdir(mode=0o700,parents=True,exist_ok=False)
    new_file(root/"original.pdf",original)
    new_file(root/"candidate.pdf",result.data)
    plan={"bucket":TEST_BUCKET,"key":KEY,"etag":etag,"metadata":meta,
          "original_sha256":sha256(original),"candidate_sha256":sha256(result.data)}
    new_file(root/"plan.json",json.dumps(plan).encode())
    event(root,"prepared")
    return plan

def load(root):
    plan=json.loads((root/"plan.json").read_text(encoding="utf-8"))
    if (plan["bucket"],plan["key"])!=(TEST_BUCKET,KEY):
        raise ValueError("invalid rehearsal target")
    original=(root/"original.pdf").read_bytes()
    candidate=(root/"candidate.pdf").read_bytes()
    if (not 0<len(candidate)<len(original)<=MAX_BYTES
            or sha256(original)!=plan["original_sha256"]
            or sha256(candidate)!=plan["candidate_sha256"]):
        raise ValueError("backup or candidate integrity failure")
    if not set(plan["metadata"])<=set(HEADERS) or plan["metadata"].get("ContentType")!="application/pdf":
        raise ValueError("invalid metadata")
    return plan,original,candidate

def put(client,data,etag,meta):
    client.put_object(Bucket=TEST_BUCKET,Key=KEY,Body=data,IfMatch=etag,**meta)

def probe(client,root,original,etag,meta):
    # Send identical bytes with a deliberately stale ETag. If ignored, stop.
    stale='"00000000000000000000000000000000"'
    if stale==etag:
        stale='"11111111111111111111111111111111"'
    event(root,"stale_probe_pending")
    try:
        put(client,original,stale,meta)
    except ClientError as exc:
        if exc.response.get("ResponseMetadata",{}).get("HTTPStatusCode")!=412:
            status=exc.response.get("ResponseMetadata",{}).get("HTTPStatusCode")
            code=str(exc.response.get("Error",{}).get("Code","unknown"))
            # Allow only bounded machine-readable codes, never response messages.
            if not code.isascii() or not code.replace("_","").replace("-","").isalnum() or len(code)>64:
                code="unknown"
            if type(status) is not int:
                status=None
            event(root,"conditional_put_unverified",http_status=status,error_code=code)
            raise ValueError(f"conditional PUT not verified: HTTP {status}, code {code}") from None
    except BotoCoreError:
        event(root,"probe_outcome_unknown")
        raise ValueError("transport failure; verify remote integrity before another write") from None
    else:
        event(root,"conditional_put_ignored")
        raise ValueError("stale PUT accepted; STOP, production unsafe")
    current,new_etag,new_meta=read(client)
    if current!=original or new_etag!=etag or new_meta!=meta:
        raise ValueError("object changed during probe")
    event(root,"stale_probe_rejected")

def execute(client,root,approved_hash,rollback=False):
    plan,original,candidate=load(root)
    if approved_hash!=plan["candidate_sha256"]:
        raise ValueError("approval mismatch")
    current,etag,meta=read(client)
    if meta!=plan["metadata"]:
        raise ValueError("metadata changed")
    before,after=(candidate,original) if rollback else (original,candidate)
    if current==after:
        event(root,"already_restored" if rollback else "already_applied")
        return
    if current!=before:
        event(root,"conflict")
        raise ValueError("unexpected current bytes; no write")
    if not rollback and etag!=plan["etag"]:
        raise ValueError("source version changed")
    # Test bucket must be exclusive throughout this rehearsal. Even a rejected
    # stale request is not proof of atomic CAS under concurrent writes.
    probe(client,root,before,etag,meta)
    event(root,"rollback_pending" if rollback else "write_pending",etag=etag)
    try:
        put(client,after,etag,meta)
    except BotoCoreError:
        event(root,"write_outcome_unknown")
        raise ValueError("transport failure; verify remote integrity before another write") from None
    check,_,check_meta=read(client)
    if check!=after or check_meta!=meta:
        event(root,"verification_failed")
        raise ValueError("verification failed; retain workspace and inspect")
    event(root,"restored" if rollback else "write_verified")

def verify(client,root):
    plan,original,candidate=load(root)
    data,etag,meta=read(client)
    state="original" if data==original else "candidate" if data==candidate else "unknown"
    return {"state":state,"size_bytes":len(data),"sha256":sha256(data),
            "original_etag_matches":etag==plan["etag"],"metadata_matches":meta==plan["metadata"]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["prepare","apply","rollback","verify"])
    p.add_argument("--workspace",required=True)
    p.add_argument("--approved-hash")
    p.add_argument("--exclusive-synthetic-test",action="store_true",required=True)
    a=p.parse_args()
    root=Path(a.workspace).resolve()
    client=test_client(TEST_BUCKET)
    if a.action=="prepare":
        plan=prepare(client,root)
        print(json.dumps({"candidate_sha256":plan["candidate_sha256"],"status":"prepared"},indent=2))
    elif a.action=="verify":
        print(json.dumps(verify(client,root),indent=2))
    else:
        execute(client,root,a.approved_hash,rollback=a.action=="rollback")
        print("Rehearsal operation verified. Keep backup and journal.")

if __name__=="__main__":
    main()
