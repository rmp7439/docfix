from io import BytesIO
from botocore.exceptions import ClientError
import pytest
import cloud_rehearsal as cr
from optimizer import Result

class Fake:
    def __init__(self,ignore=False):
        self.data=b"%PDF-"+b"x"*200
        self.ignore=ignore
        self.writes=0
    def head_object(self,**kw):
        assert kw=={"Bucket":cr.TEST_BUCKET,"Key":cr.KEY}
        return {"ETag":'"'+cr.sha256(self.data)+'"',"ContentLength":len(self.data)}
    def get_object(self,**kw):
        h=self.head_object(Bucket=kw["Bucket"],Key=kw["Key"])
        assert kw["IfMatch"]==h["ETag"]
        return dict(h,ContentType="application/pdf",Body=BytesIO(self.data))
    def put_object(self,**kw):
        h=self.head_object(Bucket=kw["Bucket"],Key=kw["Key"])
        if not self.ignore and h["ETag"]!=kw["IfMatch"]:
            raise ClientError({"ResponseMetadata":{"HTTPStatusCode":412},"Error":{"Code":"PreconditionFailed"}},"PutObject")
        self.writes+=1
        self.data=kw["Body"]

@pytest.fixture
def prepared(tmp_path,monkeypatch):
    monkeypatch.setattr(cr,"bounded_optimize",lambda *a:Result(b"%PDF-small","candidate","lossless_review"))
    c=Fake()
    root=tmp_path/"workspace"
    plan=cr.prepare(c,root)
    return c,root,plan

def test_roundtrip(prepared):
    c,r,p=prepared
    original=c.data
    cr.execute(c,r,p["candidate_sha256"])
    assert c.data==b"%PDF-small"
    cr.execute(c,r,p["candidate_sha256"])
    assert c.writes==1
    cr.execute(c,r,p["candidate_sha256"],rollback=True)
    assert c.data==original
    assert c.writes==2

def test_ignored_conditional_put_stops(prepared):
    c,r,p=prepared
    original=c.data
    c.ignore=True
    with pytest.raises(ValueError,match="stale PUT accepted"):
        cr.execute(c,r,p["candidate_sha256"])
    assert c.data==original
    assert c.writes==1

def test_conflict_and_wrong_approval(prepared):
    c,r,p=prepared
    with pytest.raises(ValueError,match="approval"):
        cr.execute(c,r,"bad")
    c.data=b"%PDF-newer"
    with pytest.raises(ValueError,match="unexpected current"):
        cr.execute(c,r,p["candidate_sha256"])
    assert c.writes==0

def test_corrupt_backup(prepared):
    c,r,p=prepared
    (r/"original.pdf").write_bytes(b"corrupt")
    with pytest.raises(ValueError,match="integrity"):
        cr.execute(c,r,p["candidate_sha256"])
    assert c.writes==0

def test_rollback_conflict(prepared):
    c,r,p=prepared
    cr.execute(c,r,p["candidate_sha256"])
    c.data=b"%PDF-newer"
    with pytest.raises(ValueError,match="unexpected current"):
        cr.execute(c,r,p["candidate_sha256"],rollback=True)
    assert c.data==b"%PDF-newer"
