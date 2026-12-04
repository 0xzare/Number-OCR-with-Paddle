"""Generate three deliberately fake numeric cards for a benchmark smoke test."""
import argparse
import csv
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="A new folder to write")
    root = parser.parse_args().folder
    root.mkdir(parents=True, exist_ok=False)
    cards = (
        ("0000123456", "000001234567890"),
        ("0000654321", "000009876543210"),
        ("0000009876", "000000005432109"),
    )
    font = ImageFont.load_default()
    resampling = getattr(Image, "Resampling", Image)
    with (root / "labels.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("image", "phone", "serial"))
        for index, (phone, serial) in enumerate(cards, 1):
            image = Image.new("RGB", (170, 72), "white")
            drawer = ImageDraw.Draw(image)
            drawer.text((12, 8), "SYNTHETIC TEST CARD", fill="black", font=font)
            drawer.text((12, 27), phone, fill="black", font=font)
            drawer.text((12, 46), serial, fill="black", font=font)
            name = f"sample-{index}.png"
            image.resize((1020, 432), resampling.NEAREST).save(root / name)
            writer.writerow((name, phone, serial))


if __name__ == "__main__":
    main()
