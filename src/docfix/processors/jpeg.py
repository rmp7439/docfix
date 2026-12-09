"""JPEG marker utilities shared by image processors."""

def strip_jpeg_metadata(data: bytes) -> bytes:
    """Remove APP metadata and comments before embedding a decoded JPEG.

    Preserve JFIF, ICC and Adobe markers needed for color interpretation.
    Scan all marker segments, including between progressive scans.
    Entropy-coded bytes, stuffed FF bytes and restart markers are unchanged.
    """
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("Invalid JPEG")
    out = bytearray(data[:2])
    pos = 2
    in_scan = False
    while pos < len(data):
        if in_scan:
            end = data.find(b"\xff", pos)
            if end < 0:
                raise ValueError("Missing JPEG end marker")
            out.extend(data[pos:end])
            pos = end
        if data[pos] != 255:
            raise ValueError("Invalid JPEG marker")
        start = pos
        while pos < len(data) and data[pos] == 255:
            pos += 1
        if pos == len(data):
            raise ValueError("Truncated JPEG marker")
        marker = data[pos]
        pos += 1
        if in_scan and (marker == 0 or 0xD0 <= marker <= 0xD7):
            out.extend(data[start:pos])
            continue
        in_scan = False
        if marker == 0xD9:
            out.extend(data[start:pos])
            return bytes(out)
        if marker == 0x01:
            out.extend(data[start:pos])
            continue
        if marker == 0 or marker == 0xD8 or 0xD0 <= marker <= 0xD7:
            raise ValueError("Unexpected JPEG marker")
        length = int.from_bytes(data[pos:pos+2], "big")
        end = pos + length
        if length < 2 or end > len(data):
            raise ValueError("Invalid JPEG segment")
        payload = data[pos+2:end]
        keep_app = ((marker == 0xE0 and payload.startswith(b"JFIF\x00"))
                    or (marker == 0xE2 and payload.startswith(b"ICC_PROFILE\x00"))
                    or (marker == 0xEE and payload.startswith(b"Adobe")))
        if marker != 0xFE and (not 0xE0 <= marker <= 0xEF or keep_app):
            out.extend(data[start:end])
        pos = end
        in_scan = marker == 0xDA
    raise ValueError("Missing JPEG end marker")


