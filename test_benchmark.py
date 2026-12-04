import json
import logging
import sys
import unittest
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import benchmark


class AccuracyTests(unittest.TestCase):
    def setUp(self):
        self.phone = "0012345678"
        self.serial = "000123456789012"
        self.fake = benchmark.Sample(Path("fixture.png"), self.phone, self.serial)

    def test_exact_metrics_keep_blank_errors_and_near_misses_in_denominator(self):
        predictions = iter([
            ("۰۰۱۲ ۳۴۵ ۶۷۸", "000-123456789012", "Success"),
            ("0012345679", self.serial, "Success"),
            (self.phone, None, "Success"),
            (None, None, "No text detected"),
            (None, None, "Error: image could not be decoded"),
        ])
        result = benchmark.measure([self.fake] * 5, lambda *_: next(predictions), "en", "cpu")
        self.assertEqual(result["images"], 5)
        self.assertEqual(result["phone_exact"], {"matches": 2, "accuracy_percent": 40.0})
        self.assertEqual(result["serial_exact"]["matches"], 2)
        self.assertEqual(result["both_exact"], {"matches": 1, "accuracy_percent": 20.0})
        self.assertEqual((result["ocr_errors"], result["no_text"]), (1, 1))

    def test_manifest_preserves_leading_zeros_and_rejects_duplicate_and_escape(self):
        manifest = Path("/fixture-benchmark/labels.csv")
        header = "image,phone,serial\n"
        row = f"fixture.png,{self.phone},{self.serial}\n"
        with patch.object(Path, "is_file", return_value=True):
            with patch.object(Path, "open", return_value=StringIO(header + row)):
                self.assertEqual(benchmark.load_manifest(manifest)[0].phone, self.phone)
            with patch.object(Path, "open", return_value=StringIO(header + row * 2)):
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    benchmark.load_manifest(manifest)
            with patch.object(Path, "open", return_value=StringIO(header + "../fixture.png,0,0\n")):
                with self.assertRaisesRegex(ValueError, "stay inside"):
                    benchmark.load_manifest(manifest)

    def test_cli_prints_only_aggregates(self):
        def read_image(*_):
            print(self.phone)
            print(self.serial, file=sys.stderr)
            logging.getLogger("paddle").error("fixture.png")
            return self.phone, self.serial, "Success"

        module = SimpleNamespace(get_ocr=lambda *_: None, process_single_image=read_image)
        stdout, stderr = StringIO(), StringIO()
        with patch.dict(sys.modules, {"main": module}), patch.object(
            benchmark, "load_manifest", return_value=[self.fake]
        ), redirect_stdout(stdout), redirect_stderr(stderr):
            self.assertEqual(benchmark.main(["labels.csv"]), 0)
        self.assertEqual(json.loads(stdout.getvalue())["both_exact"]["matches"], 1)
        self.assertNotIn(self.phone, stdout.getvalue())
        self.assertNotIn(self.serial, stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")

    def test_cli_fails_instead_of_reporting_zero_when_engine_is_missing(self):
        def fail(*_):
            raise ImportError("private path")

        module = SimpleNamespace(get_ocr=fail, process_single_image=None)
        stdout, stderr = StringIO(), StringIO()
        with patch.dict(sys.modules, {"main": module}), patch.object(
            benchmark, "load_manifest", return_value=[self.fake]
        ), redirect_stdout(stdout), redirect_stderr(stderr), self.assertRaises(SystemExit) as result:
            benchmark.main(["labels.csv"])
        self.assertEqual(result.exception.code, 1)
        self.assertNotIn("private path", stderr.getvalue())
        self.assertEqual(stdout.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
