"""Compare ECG Analyzer with WFDB XQRS and GQRS on the same ECG samples."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from ecg_analyzer import analyze
from ecg_analyzer.files import read_wfdb

from .download import download
from .mitdb import RECORDS, Score, match, pool, read_reference, write_csv

# Each pair uses the same two source recordings, with electrode motion added.
NOISE_PAIRS = {
    f"{db} dB": [f"118e{suffix}", f"119e{suffix}"]
    for db, suffix in [(24, "24"), (18, "18"), (12, "12"), (6, "06"), (0, "00"), (-6, "_6")]
}


def detect(samples: np.ndarray, fs: float) -> dict[str, np.ndarray]:
    """Run each implementation with its defaults and a fresh copy of channel 0."""
    from wfdb import processing

    return {
        "ecg-analyzer": analyze(samples.copy(), fs).peaks,
        "xqrs": processing.xqrs_detect(samples.copy(), fs, verbose=False),
        "gqrs": processing.gqrs_detect(samples.copy(), fs),
    }


def score_noisy_intervals(
    reference: np.ndarray, detected: np.ndarray, fs: float, sample_count: int
) -> Score:
    """Use only the two minutes of each four-minute cycle with added noise."""
    minute = round(60 * fs)
    segments = []
    for start in range(5 * minute, sample_count, 4 * minute):
        end = min(start + 2 * minute, sample_count)
        ref = reference[(reference >= start) & (reference < end)]
        det = detected[(detected >= start) & (detected < end)]
        segments.append(match(ref, det, fs))
    if not segments:
        raise ValueError("No noise intervals found after the initial five minutes.")
    return pool(segments)


def evaluate(path: Path, *, noisy_only: bool) -> dict[str, Score]:
    samples, fs = read_wfdb(path, channel=0)
    predictions = detect(samples, fs)
    reference = read_reference(path)
    return {
        name: score_noisy_intervals(reference, peaks, fs, len(samples))
        if noisy_only
        else match(reference, peaks, fs)
        for name, peaks in predictions.items()
    }


def compare(database: str, directory: Path, *, fetch: bool = False) -> list[dict]:
    noisy = database == "nstdb"
    if noisy:
        groups = NOISE_PAIRS
        records = [record for pair in groups.values() for record in pair]
    elif database == "mitdb":
        records = RECORDS
        groups = {
            "1xx": [r for r in records if r.startswith("1")],
            "2xx": [r for r in records if r.startswith("2")],
            "all": records,
        }
    else:
        raise ValueError(f"Unknown database: {database}")

    if fetch:
        download(directory, records, database=database)
    scores = {}
    for record in records:
        scores[record] = evaluate(directory / record, noisy_only=noisy)
        print(f"Scored {record}", flush=True)

    for label, group in groups.items():
        scores[label] = {
            name: pool([scores[record][name] for record in group]) for name in scores[group[0]]
        }
        for name, score in scores[label].items():
            print(f"{label:>6}  {name:>12}  F1 {score.metrics()['f1']:.3%}")
    return [
        {"record": label, "detector": name, **score.metrics()}
        for label, methods in scores.items()
        for name, score in methods.items()
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", choices=["mitdb", "nstdb"])
    parser.add_argument("--data", type=Path, help="directory containing the selected records")
    parser.add_argument("--download", action="store_true", help="download and verify records")
    parser.add_argument("--csv", type=Path, metavar="FILE", help="save scores as a new CSV")
    args = parser.parse_args()
    if args.csv and args.csv.exists():
        parser.error(f"Output already exists: {args.csv}")
    try:
        from wfdb import processing  # noqa: F401
    except ImportError:
        parser.error('Install WFDB with python -m pip install ".[wfdb]".')

    directory = args.data or Path("data") / args.database
    try:
        rows = compare(args.database, directory, fetch=args.download)
        if args.csv:
            write_csv(args.csv, rows)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
