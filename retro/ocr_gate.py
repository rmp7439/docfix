"""Optional offline OCR review gate. Requires locally installed Tesseract.

Do not log recognized text. No claim of correctness if both OCR readings miss
the same characters. Use only after human review and independent quality gates.
"""
import subprocess
from io import BytesIO
import unicodedata
from PIL import Image

def recognize(image, executable="tesseract", language="eng", timeout=20):
    if image.width*image.height>20_000_000:
        raise ValueError("OCR image too large")
    b=BytesIO()
    image.convert("RGB").save(b,format="PNG")
    result=subprocess.run([executable,"stdin","stdout","-l",language],
                          input=b.getvalue(),stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL,check=True,timeout=timeout)
    return " ".join(unicodedata.normalize("NFC",result.stdout.decode("utf-8")).split())

def match(original,candidate,**options):
    try:
        a,b=recognize(original,**options),recognize(candidate,**options)
        return bool(a) and a==b
    except (OSError,ValueError,subprocess.SubprocessError):
        return False
