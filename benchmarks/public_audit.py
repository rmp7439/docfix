"""Audit historical tracked binaries without reading ignored local files.

The six original JPEGs are the only permitted binary samples. Check each
distinct historical object, not just HEAD. Do not print file contents or metadata
values. This is a release gate, not proof of semantic absence of personal data.
"""
from io import BytesIO
from pathlib import PurePosixPath
from subprocess import check_output
from PIL import Image

EXPECTED = {
    "samples/synthetic/bank_document.jpg": (2400, 1800),
    "samples/synthetic/employee_form.jpg": (2480, 3508),
    "samples/synthetic/identity_card.jpg": (2400, 1500),
    "samples/synthetic/realistic/bank_document_camera.jpg": (2400, 1800),
    "samples/synthetic/realistic/employee_form_camera.jpg": (2480, 3508),
    "samples/synthetic/realistic/identity_card_camera.jpg": (2400, 1500),
}
# Only the reviewed static documentation asset is permitted; no general SVG exemption.
REVIEWED_DOC_ASSETS = {"docs/architecture.svg": {"94c815cc877465ef0becc98f2675a1dbcc8a0ef7"}}
TEXT_EXTENSIONS = {".py", ".cjs", ".md", ".yaml", ".yml", ".toml", ".txt", ".sh"}
TEXT_NAMES = {"Dockerfile", ".gitignore", ".dockerignore", ".gitleaksignore", "LICENSE"}

def git(*args):
    return check_output(["git", *args])

def main():
    commits = git("rev-list", "--all").decode().splitlines()
    seen = set()
    images = set()
    for commit in commits:
        for entry in git("ls-tree", "-rz", commit).split(b"\0"):
            if not entry:
                continue
            header, raw_path = entry.split(b"\t", 1)
            mode, kind, sha = header.decode().split()
            path = raw_path.decode()
            if kind != "blob" or mode not in {"100644", "100755"}:
                raise SystemExit("Unexpected non-regular tracked object")
            if (sha, path) in seen:
                continue
            seen.add((sha, path))
            if path in EXPECTED:
                data = git("cat-file", "blob", sha)
                with Image.open(BytesIO(data)) as im:
                    assert im.format == "JPEG" and im.size == EXPECTED[path], path
                    assert not im.getexif(), "Unexpected EXIF: " + path
                    assert not (set(im.info) - {"jfif", "jfif_version", "jfif_unit", "jfif_density", "dpi"}), "Unexpected metadata: " + path
                    im.load()
                    assert im.mode == "RGB", path
                assert data.endswith(b"\xff\xd9"), "Unexpected trailing bytes: " + path
                images.add((sha, path))
                print("JPEG metadata check passed:", path, sha[:12], EXPECTED[path])
            elif path in REVIEWED_DOC_ASSETS:
                if sha not in REVIEWED_DOC_ASSETS[path]:
                    raise SystemExit("Unreviewed documentation asset: " + path)
                git("cat-file", "blob", sha).decode("utf-8")
                print("Reviewed documentation asset:", path, sha[:12])
            elif PurePosixPath(path).suffix in TEXT_EXTENSIONS or PurePosixPath(path).name in TEXT_NAMES:
                if path == "a.txt" or path.startswith(("samples/private/", "outputs/", "benchmarks/results/")):
                    raise SystemExit("Unexpected private tracked path: " + path)
                git("cat-file", "blob", sha).decode("utf-8")
            else:
                raise SystemExit("Unexpected tracked path: " + path)
    assert {p for _, p in images} == set(EXPECTED)
    print(f"Checked {len(commits)} commits, {len(seen)} distinct path/blob pairs, {len(images)} historical JPEG versions.")

if __name__ == "__main__":
    main()
