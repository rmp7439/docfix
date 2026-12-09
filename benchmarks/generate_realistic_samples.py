
from pathlib import Path
from PIL import Image, ImageFilter, ImageChops
import random

ROOT = Path(__file__).resolve().parents[1]

INPUT_DIR = ROOT / "samples" / "synthetic"
OUTPUT_DIR = INPUT_DIR / "realistic"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

random.seed(42)


def simulate_camera(source, output):
    with Image.open(source) as original:
        image = original.convert("RGB")
        width, height = image.size

        # Simulate uneven lighting
        lighting = Image.linear_gradient("L")
        lighting = lighting.resize((width, height))
        lighting = lighting.point(
            lambda value: int(200 + value * 55 / 255)
        )

        lighting_rgb = Image.merge(
            "RGB", (lighting, lighting, lighting)
        )

        image = ImageChops.multiply(image, lighting_rgb)

        # Simulate mild camera blur
        image = image.filter(
            ImageFilter.GaussianBlur(radius=0.6)
        )

        # Simulate camera noise
        noise = Image.effect_noise(
            (width, height), 12
        ).convert("RGB")

        image = Image.blend(image, noise, 0.08)

        # Match the mobile camera's quality setting
        image.save(
            output,
            format="JPEG",
            quality=80,
            subsampling=2
        )


def main():
    samples = sorted(INPUT_DIR.glob("*.jpg"))

    if not samples:
        raise SystemExit("No synthetic samples found.")

    print("Generating realistic samples:\n")

    for source in samples:
        output = OUTPUT_DIR / (
            f"{source.stem}_camera.jpg"
        )

        simulate_camera(source, output)

        print(
            f"{output.name:35} "
            f"{output.stat().st_size / 1000:.2f} KB"
        )


if __name__ == "__main__":
    main()
