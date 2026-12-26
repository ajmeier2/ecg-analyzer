"""Measure beat detection on full MIT-BIH Arrhythmia Database records."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ecg_analyzer import analyze
from ecg_analyzer.files import read_wfdb

from .download import download

# fmt: off
RECORDS = [
    "100", "101", "102", "103", "104", "105", "106", "107", "108", "109", "111", "112",
    "113", "114", "115", "116", "117", "118", "119", "121", "122", "123", "124",
    "200", "201", "202", "203", "205", "207", "208", "209", "210", "212", "213", "214",
    "215", "217", "219", "220", "221", "222", "223", "228", "230", "231", "232", "233", "234",
]
# fmt: on

# WFDB beat labels, including paced, fusion, escape and unclassifiable beats.
BEAT_LABELS = frozenset("NLRBAaJSVrFejnE/fQ?")
TOLERANCE_MS = 150


@dataclass(frozen=True)
class Score:
    reference: int
    detected: int
    errors_ms: np.ndarray

    def metrics(self) -> dict:
        tp = len(self.errors_ms)
        return {
            "reference": self.reference,
            "detected": self.detected,
            "tp": tp,
            "fp": self.detected - tp,
            "fn": self.reference - tp,
            "sensitivity": tp / self.reference if self.reference else None,
            "precision": tp / self.detected if self.detected else None,
            "f1": 2 * tp / (self.reference + self.detected)
            if self.reference + self.detected
            else None,
            "median_abs_ms": float(np.median(self.errors_ms)) if tp else None,
            "p95_abs_ms": float(np.percentile(self.errors_ms, 95)) if tp else None,
        }


def match(reference: np.ndarray, detected: np.ndarray, fs: float) -> Score:
    """Pair the earliest compatible samples, consuming each at most once."""
    if np.any(np.diff(reference) < 0) or np.any(np.diff(detected) < 0):
        raise ValueError("Beat samples must be sorted.")
    tolerance = fs * TOLERANCE_MS / 1000
    i = j = 0
    errors = []
    while i < len(reference) and j < len(detected):
        delta = int(detected[j]) - int(reference[i])
        if delta < -tolerance:
            j += 1
        elif delta > tolerance:
            i += 1
        else:
            errors.append(1000 * abs(delta) / fs)
            i += 1
            j += 1
    return Score(len(reference), len(detected), np.asarray(errors))


def pool(scores: list[Score]) -> Score:
    return Score(
        sum(s.reference for s in scores),
        sum(s.detected for s in scores),
        np.concatenate([s.errors_ms for s in scores]),
    )


def read_reference(path: Path) -> np.ndarray:
    import wfdb

    annotations = wfdb.rdann(str(path), "atr")
    return annotations.sample[np.isin(annotations.symbol, list(BEAT_LABELS))]


def evaluate(path: Path) -> Score:
    samples, fs = read_wfdb(path, channel=0)
    detected = analyze(samples, fs).peaks
    return match(read_reference(path), detected, fs)


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("x", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()}
            )


def _report(label: str, score: Score) -> dict:
    row = {"record": label, **score.metrics()}
    f1 = f"{row['f1']:.3%}" if row["f1"] is not None else "n/a"
    print(f"{label:>5}   TP {row['tp']:6}   FP {row['fp']:4}   FN {row['fn']:4}   F1 {f1}")
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data", type=Path, default=Path("data/mitdb"), help="record directory"
    )
    parser.add_argument("--records", nargs="+", choices=RECORDS, default=RECORDS, metavar="ID")
    parser.add_argument("--download", action="store_true", help="get and verify selected files")
    parser.add_argument("--csv", type=Path, metavar="FILE", help="save metrics as a new CSV")
    args = parser.parse_args()
    if len(set(args.records)) != len(args.records):
        parser.error("Do not repeat record IDs.")
    if args.csv and args.csv.exists():
        parser.error(f"Output already exists: {args.csv}")
    try:
        import wfdb  # noqa: F401
    except ImportError:
        parser.error('Install the WFDB reader with python -m pip install ".[wfdb]".')

    scores = {}
    rows = []
    try:
        if args.download:
            download(args.data, args.records)
        for name in args.records:
            scores[name] = evaluate(args.data / name)
            rows.append(_report(name, scores[name]))
        if len(scores) > 1:
            for group in ("1", "2"):
                subset = [score for name, score in scores.items() if name.startswith(group)]
                if subset and len(subset) < len(scores):
                    rows.append(_report(group + "xx", pool(subset)))
            rows.append(_report("all", pool(list(scores.values()))))
        if args.csv:
            write_csv(args.csv, rows)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
