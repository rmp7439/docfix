"""Metadata-only, deterministic stratified sampling; no cloud access."""
import argparse
import csv
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path
from assess_sample import eligible
from reconcile import rows

from sample_band import band

def select(allowed,limit=30,seed=42):
    if not 1<=limit<=1000 or not isinstance(seed,int):
        raise ValueError("invalid sampling settings")
    strata=defaultdict(list)
    for path,(n,m) in allowed.items():
        strata[(m,band(n))].append(path)
    if not strata:
        raise ValueError("no eligible objects")
    if limit<len(strata):
        raise ValueError("limit must cover all nonempty strata")
    for group in strata.values():
        group.sort(key=lambda p:(hashlib.sha256(json.dumps([seed,p],ensure_ascii=False).encode()).digest(),p))
    counts={k:1 for k in strata}
    target=min(limit,len(allowed))
    while sum(counts.values())<target:
        options=[k for k in strata if counts[k]<len(strata[k])]
        k=min(options,key=lambda k:(counts[k]/len(strata[k]),k))
        counts[k]+=1
    manifest=[]
    report=[]
    for k in sorted(strata):
        group=strata[k]
        chosen=group[:counts[k]]
        for p in chosen:
            n,m=allowed[p]
            suffix=".pdf" if m=="application/pdf" else ".jpg"
            manifest.append({"object_path":p,"relative_path":f"sample_{len(manifest)+1:04d}"+suffix})
        report.append({"mime":k[0],"band":k[1],"population_objects":len(group),
                       "population_bytes":sum(allowed[p][0] for p in group),
                       "sample_objects":len(chosen),"sample_bytes":sum(allowed[p][0] for p in chosen)})
    return manifest,{"seed":seed,"strata":report,"selected":len(manifest),"eligible_objects":len(allowed),
                     "warning":"Private manifest contains object keys. Metadata-only selection, no downloads. Do not extrapolate without stratum-weighted analysis."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--storage",required=True)
    p.add_argument("--references",required=True)
    p.add_argument("--manifest",required=True)
    p.add_argument("--limit",type=int,default=30)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--private-metadata-workspace",action="store_true",required=True)
    a=p.parse_args()
    try:
        s=list(rows(a.storage,{"object_path","size_bytes","mime_type"}))
        r=list(rows(a.references,{"object_path","reference_type","recorded_size","recorded_mime"}))
        manifest,report=select(eligible(s,r),a.limit,a.seed)
        with os.fdopen(os.open(Path(a.manifest),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w",encoding="utf-8",newline="") as out:
            writer=csv.DictWriter(out,fieldnames=["object_path","relative_path"])
            writer.writeheader()
            writer.writerows(manifest)
            out.flush()
            os.fsync(out.fileno())
        print(json.dumps(report,indent=2))
    except (ValueError,OSError,csv.Error):
        raise SystemExit("Sampling blocked: validate private inventory and unused manifest destination.") from None

if __name__=="__main__":
    main()
