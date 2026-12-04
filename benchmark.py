#!/usr/bin/env python3
"""Measure exact OCR accuracy on a labeled local image set."""
from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import re
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import NamedTuple
from unicodedata import decimal

EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif"}
HEADER = ["image", "phone", "serial"]


class Sample(NamedTuple):
    image: Path
    phone: str
    serial: str


def normalize(value: str) -> str:
    """Map decimal digits to ASCII and ignore common layout separators."""
    return "".join(str(decimal(char, char)) for char in re.sub(r"[\s.\-‐‑–—]+", "", value))


def load_manifest(manifest: Path) -> list[Sample]:
    root = manifest.resolve().parent
    samples = []
    seen = set()
    with manifest.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != HEADER:
            raise ValueError("CSV header must be: image,phone,serial")
        for line, row in enumerate(reader, 2):
            if len(row) != 3:
                raise ValueError(f"CSV record {line}: expected three columns")
            relative = Path(row[0])
            image = (root / relative).resolve()
            if relative.is_absolute() or not image.is_relative_to(root):
                raise ValueError(f"CSV record {line}: image must stay inside the manifest folder")
            if image in seen:
                raise ValueError(f"CSV record {line}: duplicate image")
            if image.suffix.lower() not in EXTENSIONS or not image.is_file():
                raise ValueError(f"CSV record {line}: image is missing or unsupported")
            phone, serial = map(normalize, row[1:])
            if not re.fullmatch(r"[0-9]{10}", phone) or not re.fullmatch(r"[0-9]{15}", serial):
                raise ValueError(f"CSV record {line}: expected a 10-digit phone and 15-digit serial")
            seen.add(image)
            samples.append(Sample(image, phone, serial))
    if not samples:
        raise ValueError("CSV manifest contains no samples")
    return samples


def measure(samples, read_image, lang: str, device: str) -> dict:
    counts = dict.fromkeys(("phone", "serial", "both", "ocr_errors", "no_text"), 0)
    total = 0
    for sample in samples:
        total += 1
        phone, serial, status = read_image(sample.image, lang, device)
        if status != "Success":
            key = "no_text" if status == "No text detected" else "ocr_errors"
            counts[key] += 1
            continue
        phone_ok = normalize(phone or "") == sample.phone
        serial_ok = normalize(serial or "") == sample.serial
        counts["phone"] += phone_ok
        counts["serial"] += serial_ok
        counts["both"] += phone_ok and serial_ok
    if not total:
        raise ValueError("no samples to measure")
    report = {"images": total, "language": lang, "device": device}
    for key in ("phone", "serial", "both"):
        report[f"{key}_exact"] = {
            "matches": counts[key],
            "accuracy_percent": round(100 * counts[key] / total, 2),
        }
    report["ocr_errors"] = counts["ocr_errors"]
    report["no_text"] = counts["no_text"]
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Local CSV with image,phone,serial columns")
    parser.add_argument("--lang", default="en", help="OCR language (default: en)")
    parser.add_argument("--device", default="cpu", help="OCR device: cpu or gpu:<index> (default: cpu)")
    args = parser.parse_args(argv)
    if args.device != "cpu" and not re.fullmatch(r"gpu:[0-9]+", args.device):
        parser.error("--device must be cpu or gpu:<index>")
    try:
        samples = load_manifest(args.manifest)
    except (OSError, UnicodeError, csv.Error, RuntimeError):
        parser.exit(2, "Benchmark input error: could not read a valid UTF-8 manifest\n")
    except ValueError as exc:
        parser.exit(2, f"Benchmark input error: {exc}\n")

    # The normal OCR CLI shows identifiers; the benchmark prints only totals.
    previous = logging.root.manager.disable
    with open(os.devnull, "w", encoding="utf-8") as quiet:
        try:
            logging.disable(logging.CRITICAL)
            with redirect_stdout(quiet), redirect_stderr(quiet):
                from main import get_ocr, process_single_image

                get_ocr(args.lang, args.device)  # Fail explicitly if the engine cannot initialize.
                report = measure(samples, process_single_image, args.lang, args.device)
        except Exception:
            parser.exit(1, "Could not initialize or run OCR; check the Paddle installation and model files.\n")
        finally:
            logging.disable(previous)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
