"""Offline candidate generator. Never writes to source storage."""
from dataclasses import dataclass
from io import BytesIO
import base64
import hashlib
import math
import warnings

import pikepdf
import pypdfium2 as pdfium
from PIL import Image, ImageChops
from quality import barcode_match, tile_match

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 20_000_000
MAX_PAGES = 20
MIN_SAVING = 0.05

@dataclass(frozen=True)
class Result:
    data: bytes
    status: str
    reason: str

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def jpeg_image(data):
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(BytesIO(data)) as im:
            if im.format != "JPEG" or im.width * im.height > MAX_PIXELS:
                raise ValueError("unsupported_image")
            if im.mode not in ("RGB", "L") or im.getexif().get(274, 1) != 1:
                raise ValueError("unsupported_color_or_orientation")
            im.load()
            return im.copy()

def jpeg_candidate(data, quality=90):
    with jpeg_image(data) as im:
        out = BytesIO()
        options = dict(quality=quality, optimize=True, subsampling=0)
        if im.info.get("icc_profile"):
            options["icc_profile"] = im.info["icc_profile"]
        # Preserve metadata, rather than removing provenance.
        if im.info.get("exif"):
            options["exif"] = im.info["exif"]
        im.save(out, format="JPEG", **options)
        return out.getvalue()

def compare_images(a, b, exact):
    if a.size != b.size:
        return False
    diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
    if exact:
        return diff.getbbox() is None
    # Screening only; not proof of readability or authenticity.
    hist = diff.histogram()
    pixels = a.width * a.height * 3
    mse = sum((i % 256)**2 * count for i, count in enumerate(hist)) / pixels
    large_errors = sum(count for i, count in enumerate(hist) if i % 256 > 24) / pixels
    return (mse <= 6.5 and large_errors <= 0.001
            and tile_match(a, b) and barcode_match(a, b))

def eligible_pdf(pdf):
    if pdf.is_encrypted or not 1 <= len(pdf.pages) <= MAX_PAGES:
        return False
    # Conservative exclusion: signed, interactive, embedded, active or annotated files.
    forbidden = {"/AcroForm", "/Perms", "/ByteRange", "/Annots", "/OpenAction",
                 "/AA", "/JavaScript", "/EmbeddedFiles", "/XFA", "/Encrypt",
                 "/AF", "/Collection", "/RichMedia"}
    for obj in [pdf.Root, *pdf.objects]:
        if isinstance(obj, (pikepdf.Dictionary, pikepdf.Stream)):
            if forbidden.intersection(str(k) for k in obj.keys()):
                return False
            if str(obj.get("/Type", "")) == "/Sig" or str(obj.get("/FT", "")) == "/Sig":
                return False
    for page in pdf.pages:
        box = [float(x) for x in page.mediabox]
        if not all(math.isfinite(x) for x in box):
            return False
        if not (0 < box[2]-box[0] <= 2000 and 0 < box[3]-box[1] <= 2000):
            return False
    return True

def verify_pdf(original, candidate, exact):
    a = pdfium.PdfDocument(original)
    try:
        b = pdfium.PdfDocument(candidate)
        try:
            if len(a) != len(b):
                return False
            for i in range(len(a)):
                pa, pb = a[i], b[i]
                try:
                    if pa.get_size() != pb.get_size():
                        return False
                    ta, tb = pa.get_textpage(), pb.get_textpage()
                    try:
                        if ta.get_text_range() != tb.get_text_range():
                            return False
                    finally:
                        ta.close()
                        tb.close()
                    for scale in (1, 2):
                        if math.prod(pa.get_size()) * scale**2 > MAX_PIXELS:
                            return False
                        ba, bb = pa.render(scale=scale), pb.render(scale=scale)
                        try:
                            if not compare_images(ba.to_pil(), bb.to_pil(), exact):
                                return False
                        finally:
                            ba.close()
                            bb.close()
                finally:
                    pa.close()
                    pb.close()
            return True
        finally:
            b.close()
    finally:
        a.close()

def pdf_candidate(data, allow_lossy):
    with pikepdf.open(BytesIO(data), attempt_recovery=False) as pdf:
        if not eligible_pdf(pdf):
            return None, False
        changed = False
        seen = set()
        for page in pdf.pages:
            images = page.get_images() if hasattr(page, "get_images") else page.images
            if len(images) != 1:
                continue
            for _, stream in images.items():
                if stream.objgen in seen:
                    continue
                seen.add(stream.objgen)
                filters = stream.get("/Filter")
                chain = [str(f) for f in filters] if isinstance(filters, pikepdf.Array) else [str(filters)]
                if (chain not in (["/DCTDecode"], ["/ASCII85Decode", "/DCTDecode"])
                    or str(stream.get("/ColorSpace", "")) not in ("/DeviceRGB", "/DeviceGray")
                    or int(stream.get("/BitsPerComponent", 0)) != 8
                    or any(k in stream for k in ("/SMask", "/Mask", "/Decode", "/DecodeParms", "/ImageMask"))):
                    continue
                raw = stream.read_raw_bytes()
                wrapped = len(chain) == 2
                if wrapped:
                    # PDF ASCII85 has a mandatory ~> terminator, but no <~ prefix.
                    raw = base64.a85decode(raw.strip(), adobe=True)
                with jpeg_image(raw) as im:
                    if im.size != (int(stream.Width), int(stream.Height)):
                        continue
                    if (im.mode == "L") != (str(stream.ColorSpace) == "/DeviceGray"):
                        continue
                    if im.info.get("icc_profile"):
                        continue
                if wrapped:
                    stream.write(raw, filter=pikepdf.Name("/DCTDecode"))
                if allow_lossy:
                    new = jpeg_candidate(raw)
                    if len(new) < len(raw) * (1-MIN_SAVING):
                        with jpeg_image(raw) as original_im, jpeg_image(new) as candidate_im:
                            if not compare_images(original_im, candidate_im, False):
                                continue
                        stream.write(new, filter=pikepdf.Name("/DCTDecode"))
                        changed = True
        out = BytesIO()
        pdf.save(out, compress_streams=True, recompress_flate=True,
                 object_stream_mode=pikepdf.ObjectStreamMode.generate)
        return out.getvalue(), changed

def optimize(data, mime, allow_lossy=False):
    """Return original on any uncertainty. Candidates require human review."""
    if not data or len(data) > MAX_BYTES:
        return Result(data, "skipped", "input_size")
    try:
        if mime == "application/pdf" and data.startswith(b"%PDF-"):
            candidate, lossy = pdf_candidate(data, allow_lossy)
            if candidate is None:
                return Result(data, "skipped", "protected_or_complex_pdf")
            if len(candidate) >= len(data)*(1-MIN_SAVING):
                return Result(data, "unchanged", "insufficient_saving")
            valid = verify_pdf(data, candidate, not lossy)
            if not valid and lossy:
                candidate, lossy = pdf_candidate(data, False)
                if candidate is not None and len(candidate) < len(data)*(1-MIN_SAVING):
                    valid = verify_pdf(data, candidate, True)
                else:
                    return Result(data, "rejected", "quality_screen")
        elif mime == "image/jpeg" and data.startswith(b"\xff\xd8"):
            if not allow_lossy:
                return Result(data, "skipped", "jpeg_lossy_not_enabled")
            candidate = jpeg_candidate(data)
            if len(candidate) >= len(data)*(1-MIN_SAVING):
                return Result(data, "unchanged", "insufficient_saving")
            with jpeg_image(data) as a, jpeg_image(candidate) as b:
                valid = compare_images(a, b, False)
            lossy = True
        else:
            return Result(data, "skipped", "unsupported_mime")
        if not valid:
            return Result(data, "rejected", "quality_screen")
        return Result(candidate, "candidate", "lossy_review" if lossy else "lossless_review")
    except Exception:
        return Result(data, "skipped", "processing_or_validation_error")
