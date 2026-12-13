"""Offline aggregate-only feasibility assessment; no production cloud access.

Requires an authorized, immutable local sample mapped to matched inventory keys.
Size and MIME matching is not proof of source identity. Never saves candidates.
"""
import argparse
import csv
import json
import os
import stat
from pathlib import Path, PurePosixPath
from collections import Counter, defaultdict
from reconcile import rows, key, size, reconcile
from bounded import bounded_optimize, ProcessingTimeout
from optimizer import MAX_BYTES
from sample_band import band

MIMES={"application/pdf","image/jpeg"}
REASONS={"lossless_review","lossy_review","input_size","protected_or_complex_pdf",
         "insufficient_saving","quality_screen","jpeg_lossy_not_enabled",
         "unsupported_mime","processing_or_validation_error"}
def mime(v):
    return v.strip().lower()

def eligible(storage,refs):
    reconcile(storage,refs)  # validate inventory before use
    by_path=defaultdict(list)
    for r in refs:
        by_path[r["object_path"]].append(r)
    result={}
    for r in storage:
        p=r["object_path"]
        n=size(r["size_bytes"])
        m=mime(r["mime_type"])
        links=by_path[p]
        if links and n is not None and 0<n<=MAX_BYTES and m in MIMES and all(
            size(x["recorded_size"])==n and mime(x["recorded_mime"])==m for x in links
        ):
            result[p]=(n,m)
    return result

def safe_path(root,relative):
    # Require canonical forward-slash relative paths, reject Windows device/ADS
    # syntax and traversal, including symlinks and junctions.
    parts=relative.split("/")
    if not relative or "\\" in relative or ":" in relative or any(
        not p or p in (".","..") or p.endswith((".", " ")) for p in parts
    ):
        raise ValueError("invalid sample path")
    target=root
    for part in parts:
        target=target/part
        info=target.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info,"st_file_attributes",0)&0x400:
            raise ValueError("linked sample path")
    if not target.is_file() or not target.resolve().is_relative_to(root):
        raise ValueError("not a regular sample file")
    return target

def plan_sample(root,manifest,allowed,limit):
    if not 1<=limit<=1000:
        raise ValueError("invalid sample limit")
    supplied=Path(root)
    info=supplied.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info,"st_file_attributes",0)&0x400:
        raise ValueError("linked sample root")
    root=supplied.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("invalid sample directory")
    seen_keys=set()
    seen_files=set()
    plan=[]
    for row in manifest:
        p=key(row["object_path"])
        if p not in allowed or p in seen_keys:
            raise ValueError("sample contains unmatched, ineligible or duplicate key")
        path=safe_path(root,row["relative_path"])
        info=path.stat()
        inode=(info.st_dev,info.st_ino)
        if inode in seen_files or info.st_size!=allowed[p][0]:
            raise ValueError("duplicate sample file or size mismatch")
        seen_keys.add(p)
        seen_files.add(inode)
        plan.append((path,*allowed[p]))
        if len(plan)>limit:
            raise ValueError("sample exceeds limit; use explicit smaller manifest")
    if not plan:
        raise ValueError("empty sample")
    return plan

def assess(plan,allow_lossy=False,timeout=30,optimizer=bounded_optimize):
    modes=["lossless"]+(["lossy_enabled"] if allow_lossy else [])
    groups={}
    strata={}
    for mode in modes:
        groups[mode]={m:{"selected":0,"selected_bytes":0,"completed":0,
                         "candidate_count":0,"potential_saved_bytes":0,
                         "statuses":Counter(),"reasons":Counter()} for m in sorted(MIMES)}
    for path,n,m in plan:
        sk=m+"|"+band(n)
        for mode in modes:
            sg=strata.setdefault(mode,{}).setdefault(sk,{"sample_objects":0,"sample_bytes":0,"saved_bytes":0})
            sg["sample_objects"]+=1
            sg["sample_bytes"]+=n
        for mode in modes:
            g=groups[mode][m]
            g["selected"]+=1
            g["selected_bytes"]+=n
        try:
            before=path.stat()
            with path.open("rb") as stream:
                data=stream.read(MAX_BYTES+1)
            after=path.stat()
            if len(data)!=n or (before.st_size,before.st_mtime_ns,before.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):
                raise ValueError("changed sample")
        except (OSError,ValueError):
            for mode in modes:
                groups[mode][m]["statuses"]["error"]+=1
                groups[mode][m]["reasons"]["sample_read_error"]+=1
            continue
        for mode in modes:
            g=groups[mode][m]
            try:
                result=optimizer(data,m,mode=="lossy_enabled",timeout)
                if result.status not in {"candidate","unchanged","skipped","rejected"}:
                    raise ValueError("invalid result")
                if result.status=="candidate":
                    if result.reason not in {"lossless_review","lossy_review"} or not 0<len(result.data)<n*0.95 or (mode=="lossless" and result.reason!="lossless_review"):
                        raise ValueError("invalid candidate")
                    g["candidate_count"]+=1
                    g["potential_saved_bytes"]+=n-len(result.data)
                    strata[mode][sk]["saved_bytes"]+=n-len(result.data)
                elif result.data!=data:
                    raise ValueError("unexpected changed bytes")
                g["completed"]+=1
                g["statuses"][result.status]+=1
                g["reasons"][result.reason if result.reason in REASONS else "other"]+=1
            except ProcessingTimeout:
                g["statuses"]["error"]+=1
                g["reasons"]["processing_timeout"]+=1
            except Exception:
                g["statuses"]["error"]+=1
                g["reasons"]["processing_error"]+=1
        del data
    for group in groups.values():
        for g in group.values():
            g["sample_savings_percent"]=round(100*g["potential_saved_bytes"]/max(1,g["selected_bytes"]),2)
    return {"modes":groups,"strata":strata,"sample_objects":len(plan),
            "warning":"Sample only; modes are alternative estimates, not additive. Errors and skips count as zero savings. No production savings realized."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ("storage","references","sample-root","manifest"):
        p.add_argument("--"+flag,required=True)
    p.add_argument("--limit",type=int,default=30)
    p.add_argument("--timeout",type=int,choices=range(1,121),default=30)
    p.add_argument("--allow-lossy",action="store_true")
    p.add_argument("--authorized-offline-sample",action="store_true",required=True)
    a=p.parse_args()
    try:
        s=list(rows(a.storage,{"object_path","size_bytes","mime_type"}))
        r=list(rows(a.references,{"object_path","reference_type","recorded_size","recorded_mime"}))
        allowed=eligible(s,r)
        plan=plan_sample(a.sample_root,rows(a.manifest,{"object_path","relative_path"}),allowed,a.limit)
        report=assess(plan,a.allow_lossy,a.timeout)
        report["eligible_inventory_objects"]=len(allowed)
        report["eligible_inventory_bytes"]=sum(n for n,m in allowed.values())
        print(json.dumps(report,indent=2))
    except (ValueError,OSError,csv.Error):
        raise SystemExit("Assessment blocked: validate complete inventories, manifest and private sample files.") from None

if __name__=="__main__":
    main()
