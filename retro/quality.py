"""Conservative local screening. No OCR, no external services or logging."""
from collections import Counter
from PIL import ImageChops
import zxingcpp

def barcode_payloads(image):
    # Compare decoded bytes and symbology; never emit or persist payloads.
    return Counter((str(code.format), bytes(code.bytes))
                   for code in zxingcpp.read_barcodes(image.convert("RGB")))

def barcode_match(original, candidate):
    # No decoded barcode in either image does not prove none is present.
    return barcode_payloads(original) == barcode_payloads(candidate)

def tile_match(original, candidate, tile=128):
    """Reject concentrated degradation even when global statistics look good."""
    if original.size != candidate.size:
        return False
    diff = ImageChops.difference(original.convert("RGB"), candidate.convert("RGB"))
    for y in range(0, diff.height, tile):
        for x in range(0, diff.width, tile):
            with diff.crop((x,y,min(x+tile,diff.width),min(y+tile,diff.height))) as region:
                n = region.width * region.height * 3
                hist = region.histogram()
                mse = sum((i%256)**2*c for i,c in enumerate(hist))/n
                large = sum(c for i,c in enumerate(hist) if i%256 > 24)/n
                if mse > 25 or large > 0.01:
                    return False
    return True
