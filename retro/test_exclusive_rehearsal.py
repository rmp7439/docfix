import pytest
import exclusive_rehearsal as ex
import cloud_rehearsal as cr
from test_cloud_rehearsal import Fake
from optimizer import Result

class Unconditional(Fake):
    def put_object(self,**kw):
        assert "IfMatch" not in kw
        assert kw["Bucket"]==cr.TEST_BUCKET and kw["Key"]==cr.KEY
        self.writes+=1
        self.data=kw["Body"]

@pytest.fixture
def ready(tmp_path,monkeypatch):
    c=Unconditional()
    monkeypatch.setattr(ex,"FIXTURE_SHA",cr.sha256(c.data))
    monkeypatch.setattr(cr,"bounded_optimize",lambda *a:Result(b"%PDF-small","candidate","lossless_review"))
    root=tmp_path/"new"
    p=ex.prepare(c,root)
    return c,root,p

def test_roundtrip(ready):
    c,r,p=ready
    original=c.data
    ex.execute(c,r,p["candidate_sha256"])
    assert ex.verify(c,r)["state"]=="candidate"
    ex.execute(c,r,p["candidate_sha256"],rollback=True)
    assert c.data==original and c.writes==2

def test_wrong_approval(ready):
    c,r,p=ready
    with pytest.raises(ValueError,match="approval"):
        ex.execute(c,r,"bad")
    assert c.writes==0

def test_source_conflict(ready):
    c,r,p=ready
    c.data=b"%PDF-new"
    with pytest.raises(ValueError,match="source conflict"):
        ex.execute(c,r,p["candidate_sha256"])
    assert c.writes==0

def test_pending_reconcile(ready,monkeypatch):
    c,r,p=ready
    def commit_then_fail(**kw):
        c.data=kw["Body"]
        raise TimeoutError()
    monkeypatch.setattr(c,"put_object",commit_then_fail)
    with pytest.raises(ValueError,match="uncertain"):
        ex.execute(c,r,p["candidate_sha256"])
    assert ex.verify(c,r)["journal_state"]=="exclusive_pending"
    with pytest.raises(ValueError,match="journal state"):
        ex.execute(c,r,p["candidate_sha256"])
    assert ex.reconcile_pending(c,r,p["candidate_sha256"])["state"]=="candidate"

def test_pending_unknown_refused(ready,monkeypatch):
    c,r,p=ready
    def fail(**kw):
        c.data=b"%PDF-unexpected"
        raise TimeoutError()
    monkeypatch.setattr(c,"put_object",fail)
    with pytest.raises(ValueError,match="uncertain"):
        ex.execute(c,r,p["candidate_sha256"])
    with pytest.raises(ValueError,match="unknown remote"):
        ex.reconcile_pending(c,r,p["candidate_sha256"])

def test_local_lock(ready):
    c,r,p=ready
    with ex.local_lock(r):
        with pytest.raises(FileExistsError):
            ex.execute(c,r,p["candidate_sha256"])
    assert c.writes==0

def test_corrupt_backup(ready):
    c,r,p=ready
    (r/"original.pdf").write_bytes(b"bad")
    with pytest.raises(ValueError,match="integrity"):
        ex.execute(c,r,p["candidate_sha256"])
    assert c.writes==0
