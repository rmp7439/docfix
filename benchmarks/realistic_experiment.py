
from pathlib import Path
from PIL import Image, ImageOps
from time import perf_counter
from io import BytesIO
import csv

ROOT = Path(__file__).resolve().parents[1]

INPUT_DIR = ROOT / "samples" / "synthetic" / "realistic"
OUTPUT_DIR = ROOT / "outputs" / "experiment_02"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

RESOLUTIONS = [3000, 2400, 2000, 1600]
QUALITIES = [90, 85, 80, 75]


def create_pdf(image, destination, quality):
    # Use a portrait A4 canvas at approximately 300 DPI.
    page = Image.new("RGB", (2480, 3508), "white")

    fitted = image.copy()
    fitted.thumbnail(
        page.size,
        Image.Resampling.LANCZOS
    )

    x = (page.width - fitted.width) // 2
    y = (page.height - fitted.height) // 2

    page.paste(fitted, (x, y))

    page.save(
        destination,
        format="PDF",
        resolution=300.0,
        quality=quality,
        optimize=True,
        subsampling=0
    )


def experiment(source, resolution, quality, baseline_size):
    start = perf_counter()

    prefix = f"{source.stem}_{resolution}px_q{quality}"

    jpeg_path = OUTPUT_DIR / f"{prefix}.jpg"
    pdf_path = OUTPUT_DIR / f"{prefix}.pdf"

    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original)
        image = image.convert("RGB")

        image.thumbnail(
            (resolution, resolution),
            Image.Resampling.LANCZOS
        )

        image.save(
            jpeg_path,
            format="JPEG",
            quality=quality,
            optimize=True,
            subsampling=0
        )

        create_pdf(image, pdf_path, quality)

        dimensions = image.size

    elapsed = (perf_counter() - start) * 1000

    original_size = source.stat().st_size
    jpeg_size = jpeg_path.stat().st_size
    pdf_size = pdf_path.stat().st_size

    return {
        "file": source.name,
        "max_dimension": resolution,
        "quality": quality,
        "dimensions": str(dimensions),
        "original_kb": round(original_size / 1000, 2),
        "jpeg_kb": round(jpeg_size / 1000, 2),
        "baseline_pdf_kb": round(baseline_size / 1000, 2),
        "optimized_pdf_kb": round(pdf_size / 1000, 2),
        "pdf_reduction_percent": round(
            (1 - pdf_size / baseline_size) * 100, 2
        ),
        "processing_ms": round(elapsed, 2)
    }


def main():
    samples = sorted(INPUT_DIR.glob("*.jpg"))

    if not samples:
        raise SystemExit("No realistic samples found.")

    results = []

    for source in samples:
        baseline_path = OUTPUT_DIR / (
            f"{source.stem}_baseline.pdf"
        )

        with Image.open(source) as original:
            image = ImageOps.exif_transpose(original)
            image = image.convert("RGB")
            create_pdf(image, baseline_path, 95)

        baseline_size = baseline_path.stat().st_size

        print(f"\nProcessing: {source.name}")
        print(f"Baseline PDF: {baseline_size / 1000:.2f} KB")

        for resolution in RESOLUTIONS:
            for quality in QUALITIES:
                result = experiment(
                    source,
                    resolution,
                    quality,
                    baseline_size
                )

                results.append(result)

                print(
                    f"{resolution}px | Q={quality} | "
                    f"PDF: {result['optimized_pdf_kb']:.2f} KB | "
                    f"Saved: {result['pdf_reduction_percent']:.2f}% | "
                    f"{result['processing_ms']:.2f} ms"
                )

    csv_path = OUTPUT_DIR / "results.csv"

    with csv_path.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=results[0].keys()
        )
        writer.writeheader()
        writer.writerows(results)

    print(f"\nCompleted {len(results)} experiments.")
    print(f"Results saved to: {csv_path}")


if __name__ == "__main__":
    main()
