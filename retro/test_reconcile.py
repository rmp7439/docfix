import pytest
from reconcile import reconcile, rows

def obj(path,n,mime="application/pdf"):
    return {"object_path":path,"size_bytes":str(n),"mime_type":mime}

def ref(path,n,kind="document",mime="application/pdf"):
    return {"object_path":path,"reference_type":kind,"recorded_size":str(n),"recorded_mime":mime}

def test_shared_orphan_missing_and_mismatch():
    r=reconcile([obj("private/a",100),obj("private/b",200),obj("private/c",300)],
                [ref("private/a",100),ref("private/a",101,"update_document"),
                 ref("private/c",300),ref("private/missing",10)])
    assert r["storage"]["known_bytes"]==600
    assert r["reference_rows"]==4
    assert r["referenced_storage"]["known_bytes"]==400
    assert r["shared_referenced_objects"]["objects"]==1
    assert r["potential_orphans"]["known_bytes"]==200
    assert r["missing_storage_paths"]==1
    assert r["size_mismatch_reference_rows"]==1
    assert "private" not in str(r)

def test_exact_keys():
    r=reconcile([obj("x%20y",100)],[ref("x y",100)])
    assert r["potential_orphans"]["objects"]==1
    assert r["missing_storage_paths"]==1

def test_duplicate_rejected():
    with pytest.raises(ValueError):
        reconcile([obj("a",10),obj("a",10)],[])

def test_unknown_size():
    r=reconcile([obj("a","")],[ref("a","")])
    assert r["storage"]["unknown_sizes"]==1
    assert r["unknown_recorded_sizes_on_present_objects"]==1

def test_headers(tmp_path):
    p=tmp_path/"bad.csv"
    p.write_text("wrong\n1\n")
    with pytest.raises(ValueError):
        list(rows(p,{"object_path"}))
