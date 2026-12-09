"""Local synthetic workload benchmark; no private files or output images."""
import json
from io import BytesIO
from time import perf_counter
from statistics import median
from PIL import Image
from docfix.processors.selfie import process_selfie
from docfix.processors.document import process_document, embed_image


def main():
    image = Image.effect_noise((3000, 2400), 32).convert("RGB")
    stream = BytesIO()
    image.save(stream, format="JPEG", quality=90)
    data = stream.getvalue()
    reference = embed_image(data, *image.size)
    rows = []
    for name, operation, baseline in (
        ("selfie", process_selfie, len(data)),
        ("document", process_document, len(reference)),
    ):
        timings = []
        for _ in range(5):
            start = perf_counter()
            result = operation(data)
            timings.append((perf_counter() - start) * 1000)
        rows.append({"kind": name, "baseline_bytes": baseline,
                     "output_bytes": result.size,
                     "median_ms": round(median(timings), 2),
                     "max_ms": round(max(timings), 2)})
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
