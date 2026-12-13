from diagnose_paths import diagnose

def o(path,n=10):
    return dict(object_path=path,size_bytes=str(n),mime_type="application/pdf")

def r(path,n=10):
    return dict(object_path=path,recorded_size=str(n),recorded_mime="application/pdf",reference_type="document")

def test_encoded_path():
    a=diagnose([o("employees/a/doc x.pdf")],[r("employees/a/doc%20x.pdf")])
    assert a["candidate_classification"]=={"unique_normalized_path_metadata_match":1}
    assert "doc x" not in str(a)

def test_same_folder():
    a=diagnose([o("employees/a/new.pdf")],[r("employees/a/old.pdf")])
    assert a["candidate_classification"]=={"unique_same_employee_size_mime_metadata_match":1}

def test_ambiguous():
    a=diagnose([o("employees/a/new.pdf"),o("employees/b/new.pdf")],[r("employees/a/old.pdf")])
    assert a["candidate_classification"]=={"ambiguous":1}

def test_reverse_ambiguity():
    a=diagnose([o("employees/a/new.pdf")],[r("employees/a/old.pdf"),r("employees/a/other.pdf")])
    assert a["candidate_classification"]=={"ambiguous":2}

def test_no_match_and_exact_excluded():
    a=diagnose([o("employees/a/a.pdf"),o("employees/b/b.pdf",30)],
               [r("employees/a/a.pdf"),r("employees/c/c.pdf",20)])
    assert a["candidate_classification"]=={"no_candidate":1}

def test_cross_folder_size_only():
    a=diagnose([o("employees/a/new.pdf")],[r("employees/b/old.pdf")])
    assert a["candidate_classification"]=={"unique_size_mime_only_metadata_match":1}
