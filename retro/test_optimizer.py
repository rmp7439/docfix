from io import BytesIO
from pathlib import Path
import pikepdf
from PIL import Image
from optimizer import optimize, jpeg_candidate, sha256

def make_pdf():
    out = BytesIO()
    with pikepdf.new() as pdf:
        p = pdf.add_blank_page(page_size=(595,842))
        p.Contents = pdf.make_stream(b"0 0 0 rg 10 10 100 100 re f\n")
        pdf.save(out)
    return out.getvalue()

def test_valid_pdf_never_grows():
    data = make_pdf()
    r = optimize(data, "application/pdf")
    assert len(r.data) <= len(data)
    assert r.status in ("candidate","unchanged")
    if r.status == "candidate":
        with pikepdf.open(BytesIO(r.data)) as pdf:
            assert len(pdf.pages) == 1

def test_protected_pdf_unchanged():
    with pikepdf.open(BytesIO(make_pdf())) as pdf:
        pdf.Root.AcroForm = pikepdf.Dictionary(Fields=pikepdf.Array())
        out = BytesIO()
        pdf.save(out)
    data = out.getvalue()
    r = optimize(data, "application/pdf", True)
    assert r.data == data and r.status == "skipped"

def test_invalid_unchanged():
    data = b"%PDF-broken"
    assert optimize(data,"application/pdf").data == data

def test_jpeg_lossy_opt_in():
    out = BytesIO()
    Image.new("RGB",(100,100),"white").save(out,"JPEG",quality=100)
    data = out.getvalue()
    assert optimize(data,"image/jpeg").data == data
    assert len(optimize(data,"image/jpeg",True).data) <= len(data)

def test_size_guard():
    data = b"x"*(5*1024*1024+1)
    assert optimize(data,"application/pdf").status == "skipped"

def test_hash():
    assert sha256(b"abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"

def test_batch_is_non_mutating(tmp_path):
    from argparse import Namespace
    from batch import run
    source = tmp_path/"source"
    source.mkdir()
    f = source/"test.pdf"
    data = make_pdf()
    f.write_bytes(data)
    output = tmp_path/"output"
    run(Namespace(local=str(source),bucket=None,prefix="",output=str(output),
                  limit=2,min_bytes=1,allow_lossy=False,authorized_read=False))
    assert f.read_bytes() == data
    assert (output/"manifest.jsonl").exists()

def test_ascii85_lossless_unwrap():
    import base64
    from optimizer import pdf_candidate, verify_pdf
    from PIL import Image
    jpeg = BytesIO()
    Image.effect_noise((640,480), 30).convert("RGB").save(jpeg,"JPEG",quality=98)
    raw = jpeg.getvalue()
    out = BytesIO()
    with pikepdf.new() as pdf:
        p = pdf.add_blank_page(page_size=(640,480))
        image = pdf.make_stream(base64.a85encode(raw)+b"~>")
        image.Type = pikepdf.Name("/XObject")
        image.Subtype = pikepdf.Name("/Image")
        image.Width = 640
        image.Height = 480
        image.ColorSpace = pikepdf.Name("/DeviceRGB")
        image.BitsPerComponent = 8
        image.Filter = pikepdf.Array([pikepdf.Name("/ASCII85Decode"),pikepdf.Name("/DCTDecode")])
        p.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Im0=image))
        p.Contents = pdf.make_stream(b"q 640 0 0 480 0 0 cm /Im0 Do Q")
        pdf.save(out)
    data = out.getvalue()
    result = optimize(data,"application/pdf")
    assert result.status == "candidate", result.reason
    assert result.reason == "lossless_review"
    assert len(result.data) < len(data)*0.9
    with pikepdf.open(BytesIO(result.data)) as pdf:
        stream = pdf.pages[0].Resources.XObject.Im0
        assert str(stream.Filter) == "/DCTDecode"
        assert stream.read_raw_bytes() == raw
    assert verify_pdf(data,result.data,True)
