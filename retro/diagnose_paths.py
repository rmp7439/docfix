"""Offline unmatched-path diagnosis. Metadata clues only, never identity proof."""
import argparse
import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from urllib.parse import unquote
from reconcile import rows, size, key, reconcile

def folder(p):
    parts=p.split("/")
    return parts[1] if len(parts)>=3 and parts[0]=="employees" and parts[1] else None

def normalized(p):
    return unicodedata.normalize("NFC",unquote(p).replace("\\","/")).strip().lstrip("/")

def mime(v):
    return v.strip().lower() if v and v.strip().lower()!="null" else None

def clue(a,b):
    return SequenceMatcher(None,a.rsplit("/",1)[-1].casefold(),
                           b.rsplit("/",1)[-1].casefold(),autojunk=False).ratio()

def diagnose(storage,refs):
    baseline=reconcile(storage,refs)
    objects={key(r["object_path"]):r for r in storage}
    links=defaultdict(list)
    for r in refs:
        links[key(r["object_path"])].append(r)
    missing=sorted(set(links)-set(objects))
    orphan=sorted(set(objects)-set(links))
    candidates=defaultdict(dict)
    inverse=defaultdict(set)
    for a in missing:
        for b in orphan:
            actual=size(objects[b]["size_bytes"])
            mt=mime(objects[b]["mime_type"])
            exact_metadata=actual is not None and mt is not None and all(
                size(r["recorded_size"])==actual and mime(r["recorded_mime"])==mt
                for r in links[a])
            same_folder=folder(a) is not None and folder(a)==folder(b)
            if normalized(a)==normalized(b):
                label="normalized_path"
            elif same_folder and exact_metadata:
                label="same_employee_size_mime"
            elif same_folder and clue(a,b)>=0.75:
                label="same_employee_similar_filename"
            elif exact_metadata:
                label="size_mime_only"
            else:
                continue
            candidates[a][b]=(label,exact_metadata)
            inverse[b].add(a)
    counts=Counter()
    paired=0
    for a in missing:
        options=candidates[a]
        if not options:
            counts["no_candidate"]+=1
        elif len(options)!=1:
            counts["ambiguous"]+=1
        else:
            b,(label,metadata)=next(iter(options.items()))
            if len(inverse[b])!=1:
                counts["ambiguous"]+=1
            else:
                counts["unique_"+label+("_metadata_match" if metadata else "")]+=1
                paired+=1
    missing_by_type=Counter(r["reference_type"] for a in missing for r in links[a])
    def ext(p):
        suffix=p.rsplit("/",1)[-1].rsplit(".",1)[-1].lower()
        return suffix if suffix in {"pdf","jpg","jpeg","png","webp","heic"} else "other"
    missing_sizes=[size(r["recorded_size"]) for a in missing for r in links[a]]
    return {"baseline":baseline,
            "missing_reference_types":dict(missing_by_type),
            "missing_recorded_bytes_total":sum(n or 0 for n in missing_sizes),
            "missing_recorded_sizes_unknown":sum(n is None for n in missing_sizes),
            "orphan_extensions":dict(Counter(ext(b) for b in orphan)),
            "missing_employee_folders":len({folder(a) for a in missing if folder(a)}),
            "orphan_employee_folders":len({folder(b) for b in orphan if folder(b)}),
            "overlapping_employee_folders":len({folder(a) for a in missing if folder(a)} & {folder(b) for b in orphan if folder(b)}),
            "candidate_classification":dict(counts),
            "mutually_unique_candidate_pairs":paired,
            "orphans_with_any_candidate":len(inverse),
            "warning":"Clues only, not verified identity. No repair or deletion authorized."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--storage",required=True)
    p.add_argument("--references",required=True)
    a=p.parse_args()
    try:
        s=list(rows(a.storage,{"object_path","size_bytes","mime_type"}))
        r=list(rows(a.references,{"object_path","reference_type","recorded_size","recorded_mime"}))
        print(json.dumps(diagnose(s,r),indent=2))
    except (ValueError,OSError,csv.Error):
        raise SystemExit("Diagnosis failed: check complete CSV exports and field values.") from None

if __name__=="__main__":
    main()
