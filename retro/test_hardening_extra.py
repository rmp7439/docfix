from io import BytesIO
import subprocess
import pytest
from PIL import Image
from bounded import bounded_optimize, ProcessingTimeout
from inventory import summarize
import ocr_gate

def test_worker_roundtrip():
    b=BytesIO()
    Image.new("RGB",(100,100),"white").save(b,"JPEG")
    data=b.getvalue()
    result=bounded_optimize(data,"image/jpeg",False)
    assert result.data==data and result.status=="skipped"

def test_timeout(monkeypatch):
    def fail(*a,**kw):
        raise subprocess.TimeoutExpired("worker",1)
    monkeypatch.setattr(subprocess,"run",fail)
    with pytest.raises(ProcessingTimeout):
        bounded_optimize(b"test","application/pdf",timeout=1)

class FakeInventory:
    def get_paginator(self,name):
        assert name=="list_objects_v2"
        return self
    def paginate(self,**kwargs):
        yield {"Contents":[{"Key":"private/a.pdf","Size":1500000},
                           {"Key":"private/b.jpg","Size":500000}]}
        yield {"Contents":[{"Key":"private/c.pdf","Size":6000000},
                           {"Key":"private/d.txt","Size":100}]}

def test_inventory_aggregate_only():
    report=summarize(FakeInventory(),"fixture")
    assert report["objects"]==4
    assert report["groups"]["pdf"]["candidates"]==1
    assert report["groups"]["pdf"]["candidate_bytes"]==1500000
    assert "private" not in str(report)

def test_inventory_limit():
    with pytest.raises(ValueError):
        summarize(FakeInventory(),"fixture",max_objects=2)

def test_ocr_fail_closed(monkeypatch):
    def missing(*a,**kw):
        raise FileNotFoundError()
    monkeypatch.setattr(ocr_gate,"recognize",missing)
    assert not ocr_gate.match(None,None)

def test_ocr_text_change(monkeypatch):
    readings=iter(["123456","123458"])
    monkeypatch.setattr(ocr_gate,"recognize",lambda *a,**kw:next(readings))
    assert not ocr_gate.match(None,None)

def test_ocr_empty_rejected(monkeypatch):
    monkeypatch.setattr(ocr_gate,"recognize",lambda *a,**kw:"")
    assert not ocr_gate.match(None,None)
