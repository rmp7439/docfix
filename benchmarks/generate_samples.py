
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import random

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "samples" / "synthetic"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

random.seed(42)


def get_font(size):
    return ImageFont.truetype("arial.ttf", size)


def create_identity_card():
    image = Image.new("RGB", (2400, 1500), "#f5f5f0")
    draw = ImageDraw.Draw(image)

    draw.rectangle(
        (30, 30, 2370, 1470),
        outline="black",
        width=5
    )

    draw.text(
        (100, 80),
        "SYNTHETIC IDENTITY CARD",
        font=get_font(80),
        fill="black"
    )

    draw.rectangle(
        (100, 300, 650, 1000),
        fill="#cccccc",
        outline="black"
    )

    fields = [
        "Name: Test Person",
        "Date of Birth: 01/01/2000",
        "Reference: SAMPLE-0001",
        "Address: Fictional Test Address",
        "Not a valid identity document"
    ]

    for i, field in enumerate(fields):
        draw.text(
            (750, 300 + i * 130),
            field,
            font=get_font(48),
            fill="black"
        )

    draw.text(
        (100, 1300),
        "FOR SOFTWARE TESTING ONLY",
        font=get_font(50),
        fill="red"
    )

    image.save(
        OUTPUT_DIR / "identity_card.jpg",
        quality=100
    )


def create_employee_form():
    image = Image.new("RGB", (2480, 3508), "white")
    draw = ImageDraw.Draw(image)

    draw.text(
        (150, 100),
        "SYNTHETIC EMPLOYEE FORM",
        font=get_font(90),
        fill="black"
    )

    fields = [
        "Employee Reference",
        "Full Name",
        "Date of Birth",
        "Contact Information",
        "Permanent Address",
        "Current Address",
        "Educational Qualification",
        "Employment Details",
        "Emergency Contact",
        "Bank Information",
        "Nominee Information",
        "Declaration"
    ]

    for i, field in enumerate(fields):
        y = 350 + i * 230

        draw.text(
            (150, y),
            field,
            font=get_font(50),
            fill="black"
        )

        draw.line(
            (150, y + 120, 2300, y + 120),
            fill="black",
            width=3
        )

    image.save(
        OUTPUT_DIR / "employee_form.jpg",
        quality=100
    )


def create_bank_document():
    image = Image.new("RGB", (2400, 1800), "#fafafa")
    draw = ImageDraw.Draw(image)

    draw.text(
        (100, 80),
        "SYNTHETIC BANK STATEMENT",
        font=get_font(80),
        fill="black"
    )

    headers = ["Date", "Reference", "Debit", "Credit", "Balance"]
    positions = [100, 500, 1050, 1450, 1900]

    for x, header in zip(positions, headers):
        draw.text(
            (x, 300),
            header,
            font=get_font(45),
            fill="black"
        )

    for i in range(15):
        y = 420 + i * 80

        values = [
            f"{i + 1:02d}/01/2026",
            f"TEST-{i:04d}",
            f"{random.randint(100, 9999)}.00",
            "0.00",
            f"{random.randint(10000, 99999)}.00"
        ]

        for x, value in zip(positions, values):
            draw.text(
                (x, y),
                value,
                font=get_font(38),
                fill="black"
            )

        draw.line(
            (100, y + 65, 2300, y + 65),
            fill="#888888",
            width=2
        )

    image.save(
        OUTPUT_DIR / "bank_document.jpg",
        quality=100
    )


if __name__ == "__main__":
    create_identity_card()
    create_employee_form()
    create_bank_document()

    print("\nSynthetic samples generated:\n")

    for path in sorted(OUTPUT_DIR.glob("*.jpg")):
        with Image.open(path) as image:
            print(
                f"{path.name:25} "
                f"{image.width}x{image.height} "
                f"{path.stat().st_size / 1000:.2f} KB"
            )
