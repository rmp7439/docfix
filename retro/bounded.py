"""Isolate native parsers in a fresh subprocess with a hard wall-clock timeout.

No document files on disk; input and output travel through anonymous pipes.
POSIX address-space cap is best-effort for native allocations. Windows needs
a separately configured job-object/container memory limit before real data.
"""
import subprocess
import sys
from pathlib import Path
from optimizer import Result, MAX_BYTES

class ProcessingTimeout(Exception):
    pass

def bounded_optimize(data, mime, allow_lossy=False, timeout=30):
    if not 1 <= timeout <= 120 or len(data)>MAX_BYTES:
        raise ValueError("invalid bounds")
    if mime not in ("application/pdf","image/jpeg"):
        raise ValueError("unsupported MIME")
    cmd=[sys.executable, str(Path(__file__).with_name("worker.py")), mime,
         "1" if allow_lossy else "0"]
    try:
        run=subprocess.run(cmd,input=data,stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL,timeout=timeout,check=True)
    except subprocess.TimeoutExpired:
        raise ProcessingTimeout() from None
    header,sep,output=run.stdout.partition(b"\n")
    if not sep or len(header)>256 or not 0<len(output)<=MAX_BYTES:
        raise ValueError("invalid worker result")
    status,reason=header.decode("ascii").split(" ",1)
    if status not in ("candidate","unchanged","skipped","rejected"):
        raise ValueError("invalid worker status")
    if status=="candidate":
        if len(output)>=len(data)*0.95:
            raise ValueError("insufficient saving")
    elif output!=data:
        raise ValueError("unexpected changed bytes")
    return Result(output,status,reason)
