import base64
import json
import pytest
from test_session import claims, test_client as make_client

def fake_jwt(payload):
    return "e30."+base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")+".fake"

def test_no_production_bucket():
    with pytest.raises(ValueError):
        make_client("emp-docs")

def test_jwt_claims():
    assert claims(fake_jwt({"role":"anon"}))["role"]=="anon"
    with pytest.raises(ValueError):
        claims("sb_publishable_not_a_jwt")

def test_service_role_rejected(monkeypatch):
    import test_session
    answers=iter(["a"*20,"ap-south-1","11111111-1111-1111-1111-111111111111"])
    monkeypatch.setattr("builtins.input",lambda *a:next(answers))
    monkeypatch.setattr(test_session.getpass,"getpass",lambda *a:fake_jwt({"role":"service_role","ref":"a"*20}))
    with pytest.raises(ValueError):
        make_client("docfix-retro-test")
