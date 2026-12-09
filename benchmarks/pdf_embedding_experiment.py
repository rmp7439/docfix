
from pathlib import Path
from time import perf_counter
from PIL import Image, ImageOps
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab import rl_config
import csv

ROOT = Path(__file__).resolve().parents[1]

INPUT_DIR = ROOT / "samples" / "synthetic" / "realistic"
OUTPUT_DIR = ROOT / "outputs" / "experiment_03"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

RESOLUTIONS = [3000, 2400, 2000, 1600]
QUALITIES = [90, 85, 80, 75]

# Avoid unnecessary ASCII85 encoding overhead.
rl_config.useA85 = 0


def embed_jpeg_in_pdf(source, destination):
    with Image.open(source) as image:
        width, height = image.size

    page_width, page_height = A4

    # Preserve the original aspect ratio.
    scale = min(
        page_width / width,
        page_height / height
    )

    fitted_width = width * scale
    fitted_height = height * scale

    x = (page_width - fitted_width) / 2
    y = (page_height - fitted_height) / 2

    pdf = canvas.Canvas(
        str(destination),
        pagesize=A4,
        pageCompression=1
    )

    # Pass the JPEG filename directly.
    # Do not decode and rasterize the entire A4 page.
    pdf.drawImage(
        str(source),
        x,
        y,
        width=fitted_width,
        height=fitted_height
    )

    pdf.showPage()
    pdf.save()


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

        dimensions = image.size

    embed_jpeg_in_pdf(jpeg_path, pdf_path)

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
        "pdf_overhead_kb": round(
            (pdf_size - jpeg_size) / 1000, 2
        ),
        "pdf_reduction_percent": round(
            (1 - pdf_size / baseline_size) * 100, 2
        ),
        "processing_ms": round(elapsed, 2),
        "smaller_than_baseline": pdf_size < baseline_size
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

        # Embed the original JPEG without recompression.
        embed_jpeg_in_pdf(source, baseline_path)

        baseline_size = baseline_path.stat().st_size

        print(f"\nProcessing: {source.name}")

        print(
            f"Original JPEG: "
            f"{source.stat().st_size / 1000:.2f} KB"
        )

        print(
            f"Baseline PDF: "
            f"{baseline_size / 1000:.2f} KB"
        )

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
                    f"Overhead: {result['pdf_overhead_kb']:.2f} KB | "
                    f"Saved: {result['pdf_reduction_percent']:.2f}% | "
                    f"{result['processing_ms']:.2f} ms"
                )

    csv_path = OUTPUT_DIR / "results.csv"

    with csv_path.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=results[0].keys()
        )
        writer.writeheader()
        writer.writerows(results)

    successful = sum(
        result["smaller_than_baseline"]
        for result in results
    )

    print("\nExperiment completed.")
    print(f"Total experiments: {len(results)}")
    print(f"Smaller than baseline: {successful}")
    print(f"Results saved to: {csv_path}")


if __name__ == "__main__":
    main()
