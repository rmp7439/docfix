"""Report installed runtime package versions and declared license metadata."""
from importlib.metadata import distribution
from pathlib import Path
import json


def main():
    lines = Path("constraints-runtime.txt").read_text().splitlines()
    records = []
    for line in lines:
        if not line.strip() or line.startswith("#"):
            continue
        name, expected = line.split("==")
        package = distribution(name)
        if package.version != expected:
            raise RuntimeError(f"Unexpected version for {name}: {package.version}")
        metadata = package.metadata
        files = [str(p) for p in (package.files or [])
                 if ".dist-info/licenses/" in str(p)]
        records.append({"name": name, "version": package.version,
                        "license_expression": metadata.get("License-Expression"),
                        "license": metadata.get("License"),
                        "license_classifiers": [v for v in metadata.get_all("Classifier", [])
                                                if v.startswith("License ::")],
                        "license_files": files})
    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
