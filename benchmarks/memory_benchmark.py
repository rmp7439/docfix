"""Measure native-inclusive peak process memory in isolated subprocesses.

Synthetic data only. Peak RSS/working set includes imports and fixture generation.
Run from repository root: python benchmarks/memory_benchmark.py
"""
import argparse
import json
import os
import subprocess
import sys
from io import BytesIO
from time import perf_counter


def peak_memory_bytes():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                    "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(),
                                         ctypes.byref(counters), counters.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return counters.PeakWorkingSetSize
    import resource
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value if sys.platform == "darwin" else value * 1024


def worker(kind, pixels):
    from PIL import Image
    from docfix.processors.selfie import process_selfie, MAX_INPUT_BYTES
    from docfix.processors.document import process_document
    side = {12: (4000, 3000), 30: (6000, 5000)}[pixels]
    # Structured, compressible fixture avoids exceeding the real upload cap.
    image = Image.new("RGB", side, "white")
    from PIL import ImageDraw
    draw = ImageDraw.Draw(image)
    for y in range(20, side[1], 60):
        draw.text((20, y), "SYNTHETIC TEST 1234567890 " * 12, fill="black")
        draw.line((20, y+18, side[0]-20, y+18), fill="gray", width=2)
    stream = BytesIO()
    image.save(stream, "JPEG", quality=90)
    data = stream.getvalue()
    del draw, image, stream
    if len(data) > MAX_INPUT_BYTES:
        raise RuntimeError("Fixture exceeds input limit")
    before = peak_memory_bytes()
    start = perf_counter()
    result = (process_selfie if kind == "selfie" else process_document)(data)
    elapsed = perf_counter() - start
    print(json.dumps({"kind": kind, "megapixels": pixels,
                      "input_bytes": len(data), "output_bytes": result.size,
                      "elapsed_ms": round(elapsed*1000, 2),
                      "peak_before_mib": round(before/1048576, 2),
                      "peak_process_mib": round(peak_memory_bytes()/1048576, 2)}))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", choices=["selfie", "document"])
    parser.add_argument("--pixels", type=int, choices=[12, 30], default=12)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker, args.pixels)
        return
    rows = []
    for kind in ("selfie", "document"):
        for pixels in (12, 30):
            run = subprocess.run([sys.executable, __file__, "--worker", kind,
                                  "--pixels", str(pixels)], check=True,
                                 capture_output=True, text=True, timeout=120)
            rows.append(json.loads(run.stdout))
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
