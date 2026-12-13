import pytest
from assess_sample import eligible,plan_sample,assess
from optimizer import Result
from bounded import ProcessingTimeout

def obj(p,n=100):
    return dict(object_path=p,size_bytes=str(n),mime_type="application/pdf")
def ref(p,n=100):
    return dict(object_path=p,recorded_size=str(n),recorded_mime="application/pdf",reference_type="document")
def test_eligibility():
    assert eligible([obj("matched"),obj("orphan"),obj("bad")],[ref("matched"),ref("bad",99),ref("missing")])=={"matched":(100,"application/pdf")}
def test_plan_and_modes(tmp_path):
    p=tmp_path/"sample.pdf"
    p.write_bytes(b"x"*100)
    plan=plan_sample(tmp_path,[dict(object_path="matched",relative_path="sample.pdf")],{"matched":(100,"application/pdf")},1)
    def optimize(data,m,lossy,t):
        return Result(b"y"*(60 if lossy else 80),"candidate","lossy_review" if lossy else "lossless_review")
    report=assess(plan,True,optimizer=optimize)
    assert report["modes"]["lossless"]["application/pdf"]["potential_saved_bytes"]==20
    assert report["modes"]["lossy_enabled"]["application/pdf"]["potential_saved_bytes"]==40
    assert p.read_bytes()==b"x"*100
    assert "sample.pdf" not in str(report)
def test_unmatched(tmp_path):
    with pytest.raises(ValueError):
        plan_sample(tmp_path,[dict(object_path="orphan",relative_path="x")],{},1)
def test_traversal(tmp_path):
    with pytest.raises(ValueError):
        plan_sample(tmp_path,[dict(object_path="a",relative_path="../x")],{"a":(100,"application/pdf")},1)
def test_size_mismatch(tmp_path):
    (tmp_path/"x").write_bytes(b"short")
    with pytest.raises(ValueError):
        plan_sample(tmp_path,[dict(object_path="a",relative_path="x")],{"a":(100,"application/pdf")},1)
def test_timeout_denominator(tmp_path):
    p=tmp_path/"x"
    p.write_bytes(b"x"*100)
    def fail(*args):
        raise ProcessingTimeout()
    g=assess([(p,100,"application/pdf")],optimizer=fail)["modes"]["lossless"]["application/pdf"]
    assert g["selected_bytes"]==100 and g["potential_saved_bytes"]==0 and g["statuses"]["error"]==1
def test_duplicate_mapping(tmp_path):
    (tmp_path/"x").write_bytes(b"x"*100)
    with pytest.raises(ValueError):
        plan_sample(tmp_path,[dict(object_path="a",relative_path="x"),dict(object_path="b",relative_path="x")],{"a":(100,"application/pdf"),"b":(100,"application/pdf")},2)
