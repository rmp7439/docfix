
from pathlib import Path
from time import perf_counter
from PIL import Image, ImageOps
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab import rl_config
import csv
import argparse

ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = ROOT / "outputs" / "experiment_04_05"


rl_config.useA85 = 0



QUALITIES = [90, 85, 80, 75]

SELFIE_RESOLUTIONS = [1024, 800, 640, 512]
DOCUMENT_RESOLUTIONS = [None, 2000, 1600, 1200]


def embed_jpeg_in_pdf(source, destination):
    with Image.open(source) as image:
        width, height = image.size

    page_width, page_height = A4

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

    pdf.drawImage(
        str(source),
        x,
        y,
        width=fitted_width,
        height=fitted_height
    )

    pdf.showPage()
    pdf.save()


def create_result(
    category,
    profile,
    quality,
    dimensions,
    original_size,
    output_size,
    elapsed,
    filename
):
    return {
        "category": category,
        "profile": profile,
        "quality": quality,
        "dimensions": str(dimensions),
        "baseline_kb": round(original_size / 1000, 2),
        "output_kb": round(output_size / 1000, 2),
        "reduction_percent": round(
            (1 - output_size / original_size) * 100, 2
        ),
        "processing_ms": round(elapsed, 2),
        "output_file": filename
    }


def test_selfie(selfie_path):
    results = []

    with Image.open(selfie_path) as original:
        image = ImageOps.exif_transpose(original)
        image = image.convert("RGB")

        # Reproduce the existing square crop.
        size = min(image.size)

        cropped = ImageOps.fit(
            image,
            (size, size),
            method=Image.Resampling.LANCZOS
        )

        # Reference approximating the existing backend.
        baseline_path = OUTPUT_DIR / "selfie_baseline.jpg"

        cropped.save(
            baseline_path,
            format="JPEG",
            quality=90,
            subsampling=2
        )

        baseline_size = baseline_path.stat().st_size

        print("\nSELFIE COMPRESSION")
        print(f"Input dimensions: {image.size}")
        print(f"Baseline: {baseline_size / 1000:.2f} KB")

        for resolution in SELFIE_RESOLUTIONS:
            for quality in QUALITIES:
                start = perf_counter()

                candidate = cropped.copy()

                candidate.thumbnail(
                    (resolution, resolution),
                    Image.Resampling.LANCZOS
                )

                output_path = OUTPUT_DIR / (
                    f"selfie_{resolution}px_q{quality}.jpg"
                )

                candidate.save(
                    output_path,
                    format="JPEG",
                    quality=quality,
                    optimize=True,
                    subsampling=2
                )

                elapsed = (perf_counter() - start) * 1000

                results.append(
                    create_result(
                        "selfie",
                        resolution,
                        quality,
                        candidate.size,
                        baseline_size,
                        output_path.stat().st_size,
                        elapsed,
                        output_path.name
                    )
                )

    return results


def test_document(document_path):
    results = []

    # Direct embedding of the original JPEG.
    baseline_path = OUTPUT_DIR / "document_baseline.pdf"

    # Normalize orientation without changing the source.
    with Image.open(document_path) as original:
        orientation = original.getexif().get(274, 1)

    if orientation == 1:
        embed_jpeg_in_pdf(
            document_path,
            baseline_path
        )
    else:
        # Orientation correction requires a separate
        # reference image in this experimental pipeline.
        reference_path = OUTPUT_DIR / "document_reference.jpg"

        with Image.open(document_path) as original:
            reference = ImageOps.exif_transpose(original)
            reference.convert("RGB").save(
                reference_path,
                quality=95,
                subsampling=0
            )

        embed_jpeg_in_pdf(
            reference_path,
            baseline_path
        )

        print(
            "Note: document baseline was re-encoded "
            "to normalize EXIF orientation."
        )

    baseline_size = baseline_path.stat().st_size

    print("\nDOCUMENT COMPRESSION")
    print(f"Baseline PDF: {baseline_size / 1000:.2f} KB")

    for resolution in DOCUMENT_RESOLUTIONS:
        for quality in QUALITIES:
            start = perf_counter()

            profile = resolution or "original"

            jpeg_path = OUTPUT_DIR / (
                f"document_{profile}_q{quality}.jpg"
            )

            pdf_path = OUTPUT_DIR / (
                f"document_{profile}_q{quality}.pdf"
            )

            with Image.open(document_path) as original:
                image = ImageOps.exif_transpose(original)
                image = image.convert("RGB")

                if resolution is not None:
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

            results.append(
                create_result(
                    "document",
                    profile,
                    quality,
                    dimensions,
                    baseline_size,
                    pdf_path.stat().st_size,
                    elapsed,
                    pdf_path.name
                )
            )

    return results


def main():
    parser = argparse.ArgumentParser(description="Benchmark explicitly supplied, authorized local samples.")
    parser.add_argument("--selfie", type=Path, required=True)
    parser.add_argument("--document", type=Path, required=True)
    args = parser.parse_args()
    selfie_path, document_path = args.selfie, args.document
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for path in [selfie_path, document_path]:
        if not path.is_file():
            raise SystemExit(f"Missing sample: {path}")

        with Image.open(path) as image:
            print(
                f"{path.name}: "
                f"{image.size}, "
                f"{path.stat().st_size / 1000:.2f} KB"
            )

    results = test_selfie(selfie_path) + test_document(document_path)

    for result in results:
        print(
            f"{result['category']:10} | "
            f"{str(result['profile']):8} | "
            f"Q={result['quality']} | "
            f"{result['baseline_kb']:8.2f} KB -> "
            f"{result['output_kb']:8.2f} KB | "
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

    print(f"\nCompleted {len(results)} experiments.")
    print(f"Results saved to: {csv_path}")


if __name__ == "__main__":
    main()
