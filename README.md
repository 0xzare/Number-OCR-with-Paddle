# Number OCR with Paddle

Extracts **phone numbers (10 digits)** and **SIM serial numbers (15 digits)** from SIM-card images using [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR), and saves the results to an Excel file.

## Features

- Batch-processes a whole folder of images (`jpg`, `jpeg`, `png`, `bmp`, `tiff`, `tif` — case-insensitive)
- Optional recursive scan of subfolders (`-r`)
- Tolerates separators inside numbers (e.g. `0912 345-6789` is still detected)
- Excel report with auto-fitted columns + summary statistics
- One bad image never stops the batch (errors are logged per file)
- Runs on GPU or CPU (`--device gpu:0` / `--device cpu`)

## Installation

Create and activate a virtual environment:

```bash
python -m venv venv

# Linux / macOS
source venv/bin/activate

# Windows
venv\Scripts\activate
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

> **Note:** `requirements.txt` installs the GPU build of PaddlePaddle (requires CUDA). On a CPU-only machine, install `paddlepaddle==2.6.2` instead of `paddlepaddle-gpu==2.6.2`, and run with `--device cpu`.
>
> You must be connected to the internet the first time you run the app so PaddleOCR can download its models.

## Usage

```bash
# Process images in the current folder
python main.py

# Process a specific folder and choose the output file
python main.py path/to/images -o results.xlsx

# Include subfolders, run on CPU
python main.py path/to/images -r --device cpu
```

All options:

| Option | Description | Default |
|---|---|---|
| `folder` | Folder containing the images | current folder |
| `-o`, `--output` | Output Excel file path | `ocr_results_<timestamp>.xlsx` |
| `--device` | Inference device (`gpu:0`, `cpu`, ...) | `gpu:0` |
| `--lang` | OCR language | `en` |
| `-r`, `--recursive` | Also search subfolders | off |

## Use as a library

```python
from main import process_images_from_folder

df = process_images_from_folder("path/to/images", "results.xlsx", device="cpu")
```

## Output

The generated Excel file contains one row per image:

| Column | Description |
|---|---|
| Filename | Image file name |
| Full Path | Absolute path to the image |
| Phone Number | Detected 10-digit number (empty if not found) |
| Serial Number | Detected 15-digit number (empty if not found) |
| Status | `Success`, `No text detected`, or the error message |
| Processing Date | Timestamp of processing |

## Benchmark exact OCR accuracy

Use a **local, non-sensitive** set of labeled images. Put a UTF-8 CSV next to the images (or above their subfolders), with relative paths and these headers:

```csv
image,phone,serial
sample-1.png,0000123456,000001234567890
```

Keep labels as text so leading zeros survive. Each row needs both a 10-digit phone and a 15-digit serial. Use synthetic or otherwise non-sensitive numbers; do not commit a labeled dataset or share the default Excel OCR logs/output. The benchmark reports aggregate counts only, without saving per-image predictions, paths, or labels.

```bash
# Optional: generate only a smoke-test set with fake numbers (requires Pillow).
python generate_benchmark_fixture.py benchmark-data
python benchmark.py benchmark-data/labels.csv --device cpu

# Run metric and CLI tests without the Paddle model or an image dataset.
python -m unittest -v test_benchmark.py
```

Phone, serial, and both-fields exact accuracy each use **all labeled images** as the denominator, including OCR errors and no-text cases. A single wrong digit fails that field; common separators and digit glyph variants do not. Publish the sample size, model/dependency versions, device, and a description of the non-sensitive dataset alongside any score. The three generated cards only exercise the workflow; they are not evidence of accuracy on real SIM cards.
