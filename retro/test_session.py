"""Interactive test-only Supabase session. No tokens persisted or printed."""
import base64
import getpass
import json
import re
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError
from boto3 import client
from botocore.config import Config

TEST_BUCKET = "docfix-retro-test"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def claims(token):
    # Local sanity check only; Supabase validates credentials and RLS server-side.
    try:
        parts=token.split(".")
        if len(parts)!=3:
            raise ValueError()
        return json.loads(base64.urlsafe_b64decode(parts[1]+"="*((-len(parts[1]))%4)))
    except Exception:
        raise ValueError("expected legacy JWT-shaped key") from None

def test_client(bucket):
    if bucket!=TEST_BUCKET:
        raise ValueError("only synthetic test bucket allowed")
    ref=input("Supabase project reference: ").strip()
    region=input("Supabase S3 region: ").strip()
    expected_uid=input("Dedicated test user UID: ").strip()
    if not re.fullmatch(r"[a-z0-9]{20}",ref) or not re.fullmatch(r"[a-z]{2}-[a-z]+-[0-9]+",region):
        raise ValueError("invalid project reference or region")
    if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}",expected_uid):
        raise ValueError("invalid user UID")
    anon=getpass.getpass("Legacy anon key (hidden): ").strip()
    ac=claims(anon)
    if ac.get("role")!="anon" or ac.get("ref")!=ref:
        raise ValueError("use only this project's legacy anon key; never service_role")
    password=getpass.getpass("Dedicated test user password (hidden): ")
    url=f"https://{ref}.supabase.co/auth/v1/token?grant_type=password"
    payload=json.dumps({"email":"docfix-retro@example.com","password":password}).encode()
    req=Request(url,data=payload,headers={"apikey":anon,"Content-Type":"application/json"},method="POST")
    try:
        with build_opener(NoRedirect()).open(req,timeout=15) as response:
            raw=response.read(65537)
            if len(raw)>65536:
                raise ValueError()
            session=json.loads(raw)
        token=session["access_token"]
        if session["user"]["id"].lower()!=expected_uid.lower():
            raise ValueError()
        tc=claims(token)
        if tc.get("sub","").lower()!=expected_uid.lower() or tc.get("role")!="authenticated":
            raise ValueError()
    except (URLError, OSError, ValueError, KeyError, TypeError, AttributeError):
        raise RuntimeError("test login failed or identity mismatch; check inputs locally") from None
    return client("s3",endpoint_url=f"https://{ref}.storage.supabase.co/storage/v1/s3",
                  region_name=region,aws_access_key_id=ref,aws_secret_access_key=anon,
                  aws_session_token=token,config=Config(signature_version="s3v4",
                  connect_timeout=10,read_timeout=90,retries={"total_max_attempts":1},
                  request_checksum_calculation="when_required",
                  response_checksum_validation="when_required",
                  s3={"addressing_style":"path"}))

# Helper module is not a pytest test suite.
__test__ = False
