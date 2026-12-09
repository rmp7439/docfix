#!/usr/bin/env bash
# Build native dependencies against the actual Lambda Python 3.13 base image.
# Requires Docker and Python 3 on the host; never contacts an AWS account.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
build="$root/.aws-build"
mkdir -p "$build"
work="$(mktemp -d "$build/package.XXXXXX")"
trap 'rm -rf "$work"' EXIT
mkdir "$work/function"
image="public.ecr.aws/lambda/python:3.13"
docker run --rm --platform linux/amd64 --user "$(id -u):$(id -g)" \
  --entrypoint /bin/sh -e HOME=/tmp \
  -v "$root:/src:ro" -v "$work/function:/out" "$image" -ec '
    mkdir /tmp/docfix-build
    cp /src/pyproject.toml /src/README.md /src/LICENSE /src/constraints-runtime.txt /tmp/docfix-build/
    cp -R /src/src /tmp/docfix-build/src
    cd /tmp/docfix-build
    python -m pip install --no-cache-dir -c constraints-runtime.txt --target /out .
    PYTHONPATH=/out python -c "from docfix.lambda_handler import handler; import boto3; from botocore.session import get_session; assert handler({}, None)[\"status\"] == 400; assert \"IfNoneMatch\" in get_session().get_service_model(\"s3\").operation_model(\"PutObject\").input_shape.members"
    PYTHONPATH=/out python -c "from PIL import Image; from io import BytesIO; from docfix.processors.document import process_document; b=BytesIO(); Image.new(\"RGB\",(50,80),\"white\").save(b,\"JPEG\"); assert process_document(b.getvalue()).data.startswith(b\"%PDF-\")"
  '
python - "$work/function" "$work/function.zip" <<'PY'
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import sys
root, dest = map(Path, sys.argv[1:])
files = [p for p in root.rglob("*") if p.is_file()]
assert sum(p.stat().st_size for p in files) < 250 * 1024 * 1024
with ZipFile(dest, "w", ZIP_DEFLATED) as archive:
    for p in files:
        archive.write(p, p.relative_to(root))
print(f"Lambda zip: {dest.stat().st_size / 1024**2:.2f} MiB")
PY
# Publish only after package validation. Keep a directory for SAM deployment.
rm -rf "$build/function"
mv "$work/function" "$build/function"
mv "$work/function.zip" "$build/function.zip"
