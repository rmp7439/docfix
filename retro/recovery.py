"""Local-only backup and rollback rehearsal; never connect to cloud storage.

Requires an exclusive maintenance window for the local fixture. The hash checks
are not atomic CAS against external writers. No production use.
"""
import hashlib
import json
import os
from pathlib import Path
import tempfile
from optimizer import optimize, MAX_BYTES

def digest(data):
    return hashlib.sha256(data).hexdigest()

def read_bounded(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular file required")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES+1)
    if not data or len(data)>MAX_BYTES:
        raise ValueError("invalid file size")
    return data

def create_new(path, data):
    fd = os.open(path, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
    with os.fdopen(fd,"wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())

def atomic_replace(path, data, expected):
    # Caller must prevent external writers for the entire operation.
    fd, name = tempfile.mkstemp(prefix=".retro-", dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if digest(read_bounded(path)) != expected:
            raise ValueError("source changed")
        os.replace(name,path)
        if digest(read_bounded(path)) != digest(data):
            raise RuntimeError("post-write verification failed")
    finally:
        if os.path.exists(name):
            os.unlink(name)

def prepare(source, workspace, mime, allow_lossy=False):
    """Create backup + candidate + immutable plan. No replacement."""
    source, workspace = Path(source).resolve(), Path(workspace).resolve()
    if source == workspace or source in workspace.parents:
        raise ValueError("separate workspace required")
    original = read_bounded(source)
    result = optimize(original,mime,allow_lossy)
    if result.status != "candidate":
        raise ValueError("no eligible candidate")
    workspace.mkdir(mode=0o700, parents=True, exist_ok=False)
    create_new(workspace/"original.bin", original)
    create_new(workspace/"candidate.bin", result.data)
    plan = {"source":str(source),"original":digest(original),
            "candidate":digest(result.data),"mime":mime,"reason":result.reason}
    create_new(workspace/"plan.json",json.dumps(plan).encode())
    return plan

def checked_plan(workspace):
    workspace = Path(workspace)
    with (workspace/"plan.json").open(encoding="utf-8") as f:
        plan = json.load(f)
    original = read_bounded(workspace/"original.bin")
    candidate = read_bounded(workspace/"candidate.bin")
    if digest(original)!=plan["original"] or digest(candidate)!=plan["candidate"]:
        raise ValueError("backup or candidate integrity failure")
    return plan,original,candidate

def apply_fixture(workspace, approved_candidate_hash, *, exclusive=False):
    if not exclusive:
        raise ValueError("exclusive fixture access required")
    plan,original,candidate = checked_plan(workspace)
    if approved_candidate_hash != plan["candidate"]:
        raise ValueError("candidate approval mismatch")
    source = Path(plan["source"])
    current = digest(read_bounded(source))
    if current == plan["candidate"]:
        return "already_applied"
    atomic_replace(source,candidate,plan["original"])
    return "applied"

def rollback_fixture(workspace, *, exclusive=False):
    if not exclusive:
        raise ValueError("exclusive fixture access required")
    plan,original,candidate = checked_plan(workspace)
    source = Path(plan["source"])
    current = digest(read_bounded(source))
    if current == plan["original"]:
        return "already_restored"
    atomic_replace(source,original,plan["candidate"])
    return "restored"
