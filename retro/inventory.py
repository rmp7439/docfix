"""Aggregate S3 object metadata only. No object body reads or writes."""
import argparse
import json
import os
from collections import defaultdict
from pathlib import PurePosixPath
from urllib.parse import urlsplit
from optimizer import MAX_BYTES

def summarize(client,bucket,prefix="",min_bytes=1000000,max_objects=10000):
    if not 1<=max_objects<=100000 or not 1<=min_bytes<=MAX_BYTES:
        raise ValueError("invalid limits")
    groups=defaultdict(lambda:dict(files=0,bytes=0,candidates=0,candidate_bytes=0))
    count=0
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket,Prefix=prefix):
        for obj in page.get("Contents",[]):
            count+=1
            if count>max_objects:
                raise ValueError("inventory limit exceeded; no partial report")
            size=obj["Size"]
            if type(size)!=int or size<0:
                raise ValueError("invalid object size")
            suffix=PurePosixPath(obj["Key"]).suffix.lower()
            kind={".pdf":"pdf",".jpg":"jpeg",".jpeg":"jpeg"}.get(suffix,"other")
            row=groups[kind]
            row["files"]+=1
            row["bytes"]+=size
            if kind!="other" and min_bytes<=size<=MAX_BYTES:
                row["candidates"]+=1
                row["candidate_bytes"]+=size
    return {"objects":count,"classification":"filename extension, not verified MIME",
            "min_bytes":min_bytes,"max_bytes":MAX_BYTES,"groups":dict(groups)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bucket",required=True)
    p.add_argument("--prefix",default="")
    p.add_argument("--min-bytes",type=int,default=1000000)
    p.add_argument("--max-objects",type=int,default=10000)
    p.add_argument("--authorized-read",action="store_true",required=True)
    a=p.parse_args()
    from boto3 import client
    from botocore.config import Config
    endpoint=os.environ["RETRO_S3_ENDPOINT"]
    u=urlsplit(endpoint)
    if u.scheme!="https" or not u.hostname or u.username or u.password:
        raise ValueError("HTTPS endpoint required")
    s3=client("s3",endpoint_url=endpoint,region_name=os.environ["RETRO_S3_REGION"],
              aws_access_key_id=os.environ["RETRO_S3_ACCESS_KEY"],
              aws_secret_access_key=os.environ["RETRO_S3_SECRET_KEY"],
              config=Config(connect_timeout=5,read_timeout=15,
                            retries={"total_max_attempts":2},s3={"addressing_style":"path"}))
    print(json.dumps(summarize(s3,a.bucket,a.prefix,a.min_bytes,a.max_objects),indent=2))

if __name__=="__main__":
    main()
