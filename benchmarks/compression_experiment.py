
from pathlib import Path
from PIL import Image, ImageOps
from time import perf_counter
import csv

ROOT = Path(__file__).resolve().parents[1]

INPUT_DIR = ROOT / "samples" / "synthetic"
OUTPUT_DIR = ROOT / "outputs" / "experiment_01"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

RESOLUTIONS = [2400, 2000, 1600, 1200]
QUALITIES = [90, 85, 80, 75, 70]


def compress_image(source, max_dimension, quality):
    start = perf_counter()

    original_size = source.stat().st_size

    output_path = OUTPUT_DIR / (
        f"{source.stem}_{max_dimension}px_q{quality}.jpg"
    )

    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original)
        image = image.convert("RGB")

        original_dimensions = image.size

        image.thumbnail(
            (max_dimension, max_dimension),
            Image.Resampling.LANCZOS
        )

        image.save(
            output_path,
            format="JPEG",
            quality=quality,
            optimize=True,
            subsampling=0
        )

        final_dimensions = image.size

    compressed_size = output_path.stat().st_size

    reduction = (
        1 - compressed_size / original_size
    ) * 100

    elapsed = (perf_counter() - start) * 1000

    return {
        "file": source.name,
        "original_dimensions": str(original_dimensions),
        "compressed_dimensions": str(final_dimensions),
        "max_dimension": max_dimension,
        "quality": quality,
        "original_kb": round(original_size / 1000, 2),
        "compressed_kb": round(compressed_size / 1000, 2),
        "reduction_percent": round(reduction, 2),
        "processing_ms": round(elapsed, 2)
    }


def main():
    samples = sorted(INPUT_DIR.glob("*.jpg"))

    if not samples:
        raise SystemExit("No synthetic JPG samples found.")

    results = []

    for source in samples:
        print(f"\nProcessing: {source.name}")

        for resolution in RESOLUTIONS:
            for quality in QUALITIES:

                result = compress_image(
                    source,
                    resolution,
                    quality
                )

                results.append(result)

                print(
                    f"{resolution:4}px | "
                    f"Q={quality} | "
                    f"{result['original_kb']:8.2f} KB -> "
                    f"{result['compressed_kb']:8.2f} KB | "
                    f"Saved: {result['reduction_percent']:6.2f}% | "
                    f"{result['processing_ms']:7.2f} ms"
                )

    csv_path = OUTPUT_DIR / "results.csv"

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=results[0].keys()
        )

        writer.writeheader()
        writer.writerows(results)

    print("\nExperiment completed.")
    print(f"Total experiments: {len(results)}")
    print(f"Results saved to: {csv_path}")


if __name__ == "__main__":
    main()
