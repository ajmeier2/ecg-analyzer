"""Check published summary tables offline, without storing recordings in Git."""

import csv
import unittest
from pathlib import Path

from benchmarks.compare import NOISE_PAIRS
from benchmarks.mitdb import RECORDS

BENCHMARKS = Path(__file__).resolve().parents[1] / "benchmarks"
METHODS = ("ecg-analyzer", "xqrs", "gqrs")


def read_rows(name):
    with (BENCHMARKS / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


class ResultsTests(unittest.TestCase):
    def test_original_benchmark_reproduced_in_comparison(self):
        rows = [
            {key: value for key, value in row.items() if key != "detector"}
            for row in read_rows("comparison.csv")
            if row["detector"] == "ecg-analyzer"
        ]
        self.assertEqual(rows, read_rows("results.csv"))

    def test_complete_tables_and_pooled_metrics(self):
        groups = {
            "1xx": [r for r in RECORDS if r.startswith("1")],
            "2xx": [r for r in RECORDS if r.startswith("2")],
            "all": RECORDS,
        }
        for filename, splits in [("comparison.csv", groups), ("noise.csv", NOISE_PAIRS)]:
            rows = read_rows(filename)
            indexed = {(row["record"], row["detector"]): row for row in rows}
            self.assertEqual(len(indexed), len(rows))
            names = set(splits).union(*splits.values())
            self.assertEqual(set(indexed), {(r, m) for r in names for m in METHODS})
            for (record, method), row in indexed.items():
                with self.subTest(record=record, method=method):
                    self.assertEqual(row["reference"], indexed[record, METHODS[0]]["reference"])
                    ref, det, tp, fp, fn = (
                        int(row[k]) for k in ("reference", "detected", "tp", "fp", "fn")
                    )
                    self.assertEqual((ref, det), (tp + fn, tp + fp))
                    self.assertEqual(float(row["f1"]), round(2 * tp / (ref + det), 6))
                    self.assertEqual(float(row["precision"]), round(tp / det, 6))
                    self.assertEqual(float(row["sensitivity"]), round(tp / ref, 6))
                    if record in splits:
                        for field in ("tp", "fp", "fn"):
                            total = sum(int(indexed[r, method][field]) for r in splits[record])
                            self.assertEqual(int(row[field]), total)
