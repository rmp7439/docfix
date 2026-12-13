"""Exclusive synthetic replacement rehearsal; NOT a production maintenance lock."""
import argparse
import json
import os
from contextlib import contextmanager
from pathlib import Path
import cloud_rehearsal as cr
from test_session import TEST_BUCKET, test_client

# Pin the known synthetic fixture. Never accept arbitrary employee documents.
FIXTURE_SHA = "65c299534b2a5ac75f1f87da5734a049d821042ab08177c3a2581192a854105f"

@contextmanager
def local_lock(root):
    lock=root/"exclusive.lock"
    fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        os.close(fd)
        yield
    finally:
        lock.unlink()

def record(root,state,**fields):
    cr.event(root,state,**fields)

def last(root):
    entries=[json.loads(line) for line in (root/"journal.jsonl").read_text(encoding="utf-8").splitlines()]
    if not entries:
        raise ValueError("empty journal")
    return entries[-1]

def load(root):
    plan,original,candidate=cr.load(root)
    if plan["original_sha256"]!=FIXTURE_SHA:
        raise ValueError("not the known synthetic fixture")
    return plan,original,candidate

def prepare(client,root):
    data,_,_=cr.read(client)
    if cr.sha256(data)!=FIXTURE_SHA:
        raise ValueError("not the known synthetic fixture")
    plan=cr.prepare(client,root)
    load(root)
    record(root,"exclusive_original",etag=plan["etag"])
    return plan

def observe(client,root):
    plan,original,candidate=load(root)
    data,etag,meta=cr.read(client)
    if meta!=plan["metadata"]:
        raise ValueError("metadata conflict; stop")
    state="original" if data==original else "candidate" if data==candidate else "unknown"
    return state,etag,len(data),cr.sha256(data)

def verify(client,root):
    state,etag,n,digest=observe(client,root)
    return {"state":state,"size_bytes":n,"sha256":digest,"metadata_matches":True,
            "journal_state":last(root)["state"]}

def execute(client,root,approved_hash,rollback=False):
    with local_lock(root):
        plan,original,candidate=load(root)
        if approved_hash!=plan["candidate_sha256"]:
            raise ValueError("approval mismatch")
        entry=last(root)
        before,after=("candidate","original") if rollback else ("original","candidate")
        if entry["state"]!="exclusive_"+before:
            raise ValueError("unexpected journal state; no write; inspect verify output")
        state,etag,_,_=observe(client,root)
        if state!=before or etag!=entry["etag"]:
            raise ValueError("source conflict; no write")
        record(root,"exclusive_pending",before=before,after=after,etag=etag)
        # Deliberately no IfMatch: the provider ignored it in testing.
        # Exclusivity is an operator prerequisite, NOT enforced by this call.
        try:
            client.put_object(Bucket=TEST_BUCKET,Key=cr.KEY,
                              Body=original if rollback else candidate,**plan["metadata"])
            state,new_etag,_,_=observe(client,root)
            if state!=after:
                raise ValueError("readback mismatch")
        except Exception:
            # Leave durable pending state even if the server committed the write.
            raise ValueError("write outcome uncertain; STOP and run verify") from None
        record(root,"exclusive_"+after,etag=new_etag)

def reconcile_pending(client,root,approved_hash):
    with local_lock(root):
        plan,_,_=load(root)
        if approved_hash!=plan["candidate_sha256"]:
            raise ValueError("approval mismatch")
        entry=last(root)
        if entry["state"]!="exclusive_pending":
            raise ValueError("no pending operation")
        state,etag,_,_=observe(client,root)
        # Do not automatically retry or perform a compensating write.
        if state not in (entry["before"],entry["after"]):
            raise ValueError("unknown remote bytes; stop")
        record(root,"exclusive_"+state,etag=etag,reconciled=True)
        return {"state":state,"reconciled":True,"cloud_write":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["prepare","verify","apply","rollback","reconcile"])
    p.add_argument("--workspace",required=True)
    p.add_argument("--approved-hash")
    p.add_argument("--exclusive-synthetic-test",action="store_true",required=True)
    a=p.parse_args()
    root=Path(a.workspace).resolve()
    c=test_client(TEST_BUCKET)
    if a.action=="prepare":
        plan=prepare(c,root)
        out={"state":"prepared","candidate_sha256":plan["candidate_sha256"]}
    elif a.action=="verify":
        out=verify(c,root)
    elif a.action=="reconcile":
        out=reconcile_pending(c,root,a.approved_hash)
    else:
        execute(c,root,a.approved_hash,rollback=a.action=="rollback")
        out=verify(c,root)
    print(json.dumps(out,indent=2))

if __name__=="__main__":
    main()
