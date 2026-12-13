from io import BytesIO
import pytest
import pikepdf
import qrcode
from PIL import Image
from reportlab.pdfgen import canvas
from optimizer import optimize, verify_pdf, sha256
from quality import barcode_match, tile_match

def pdf_bytes(pages=2, signed=False):
    b=BytesIO()
    c=canvas.Canvas(b)
    for i in range(pages):
        c.drawString(30,700,f"Synthetic document page {i}")
        c.showPage()
    c.save()
    if not signed:
        return b.getvalue()
    out=BytesIO()
    with pikepdf.open(b) as pdf:
        # Signature marker fixture, not a cryptographically signed PDF.
        sig=pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name("/Sig"),
                    ByteRange=pikepdf.Array([0,10,20,30])))
        pdf.Root.Perms=pikepdf.Dictionary(DocMDP=sig)
        pdf.save(out)
    return out.getvalue()

def test_qr_payload_change():
    a=qrcode.make("SYNTHETIC-ONE").convert("RGB")
    b=qrcode.make("SYNTHETIC-TWO").convert("RGB")
    assert barcode_match(a,a)
    assert not barcode_match(a,b)
    assert not barcode_match(a,Image.new("RGB",a.size,"white"))

def test_local_tile_damage():
    a=Image.new("RGB",(1024,1024),"white")
    b=a.copy()
    b.paste("black",(10,10,30,30))
    assert not tile_match(a,b)

def test_signature_marker_skip():
    data=pdf_bytes(signed=True)
    result=optimize(data,"application/pdf",True)
    assert result.status=="skipped" and result.data==data

def test_multipage_text_and_count():
    a=pdf_bytes(2)
    assert verify_pdf(a,a,True)
    assert not verify_pdf(a,pdf_bytes(1),True)
    r=optimize(a,"application/pdf")
    assert len(r.data)<=len(a)
    assert verify_pdf(a,r.data,True)

def test_encrypted_skip():
    out=BytesIO()
    with pikepdf.open(BytesIO(pdf_bytes())) as pdf:
        pdf.save(out,encryption=pikepdf.Encryption(owner="test-owner",user="test-user"))
    data=out.getvalue()
    assert optimize(data,"application/pdf",True).data==data

def test_recovery_rehearsal(tmp_path,monkeypatch):
    import recovery
    from optimizer import Result
    source=tmp_path/"fixture.jpg"
    original=b"synthetic original"
    candidate=b"synthetic"
    source.write_bytes(original)
    monkeypatch.setattr(recovery,"optimize",lambda *a:Result(candidate,"candidate","lossy_review"))
    workspace=tmp_path/"backup"
    plan=recovery.prepare(source,workspace,"image/jpeg")
    assert source.read_bytes()==original
    with pytest.raises(ValueError):
        recovery.apply_fixture(workspace,"bad",exclusive=True)
    with pytest.raises(ValueError):
        recovery.apply_fixture(workspace,plan["candidate"])
    assert recovery.apply_fixture(workspace,plan["candidate"],exclusive=True)=="applied"
    assert source.read_bytes()==candidate
    assert recovery.apply_fixture(workspace,plan["candidate"],exclusive=True)=="already_applied"
    source.write_bytes(b"newer content")
    with pytest.raises(ValueError):
        recovery.rollback_fixture(workspace,exclusive=True)
    assert source.read_bytes()==b"newer content"
    source.write_bytes(candidate)
    assert recovery.rollback_fixture(workspace,exclusive=True)=="restored"
    assert source.read_bytes()==original
    assert recovery.rollback_fixture(workspace,exclusive=True)=="already_restored"

def test_corrupt_backup_blocks_apply(tmp_path,monkeypatch):
    import recovery
    from optimizer import Result
    source=tmp_path/"fixture.jpg"
    source.write_bytes(b"original")
    monkeypatch.setattr(recovery,"optimize",lambda *a:Result(b"small","candidate","lossy_review"))
    workspace=tmp_path/"backup"
    plan=recovery.prepare(source,workspace,"image/jpeg")
    (workspace/"original.bin").write_bytes(b"corrupted")
    with pytest.raises(ValueError):
        recovery.apply_fixture(workspace,plan["candidate"],exclusive=True)
    assert source.read_bytes()==b"original"
