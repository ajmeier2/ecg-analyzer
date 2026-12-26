"""Read uniformly sampled ECGs and export signal and beat tables."""

from __future__ import annotations

import csv
import math
from pathlib import Path

import numpy as np

from .core import Analysis


def _number(text: str, column: str, line: int) -> float:
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not math.isfinite(value):
        raise ValueError(f"Line {line}: expected a finite number in column {column!r}.")
    return value


def _timestamp_rate(times: list[float]) -> float:
    if len(times) < 2:
        raise ValueError("At least two timestamps are required.")
    span = times[-1] - times[0]
    if not math.isfinite(span):
        raise ValueError("Timestamp range is too large.")
    dt = np.diff(times)
    if np.any(dt <= 0):
        raise ValueError("Timestamps must increase strictly, in seconds.")
    period = span / (len(times) - 1)
    if not np.allclose(dt, period, rtol=0.05, atol=1e-10):
        raise ValueError("Timestamps are uneven. Check for dropped samples or timing jitter.")
    # Subtracting Unix timestamps can move an exact 100 Hz record just
    # outside the supported range. Snap within one part per million only.
    rate = (len(times) - 1) / span
    if not math.isfinite(rate):
        raise ValueError("Timestamp spacing is too small.")
    nearest = round(rate)
    return float(nearest) if math.isclose(rate, nearest, rel_tol=1e-6) else rate


def read_csv(
    path: Path, column: str, *, fs: float | None = None, time_column: str | None = None
) -> tuple[np.ndarray, float]:
    """Read one column, preserving every row so gaps never silently shorten time."""
    if (fs is None) == (time_column is None):
        raise ValueError("Specify either a sampling rate or a timestamp column.")
    if column == time_column:
        raise ValueError("Time and ECG must be different columns.")
    samples: list[float] = []
    times: list[float] = []
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = csv.reader(file, strict=True)
        header = [s.strip() for s in next(rows, [])]
        if not header or not all(header) or len(set(header)) != len(header):
            raise ValueError("Expected a CSV header with unique, nonempty column names.")
        for field in (column, time_column):
            if field is not None and field not in header:
                raise ValueError(f"Missing column {field!r}. Available: {', '.join(header)}.")
        lead_index = header.index(column)
        clock_index = header.index(time_column) if time_column is not None else None
        for row in rows:
            if len(row) != len(header):
                raise ValueError(f"Line {rows.line_num}: expected {len(header)} fields.")
            samples.append(_number(row[lead_index], column, rows.line_num))
            if clock_index is not None:
                times.append(_number(row[clock_index], header[clock_index], rows.line_num))
    rate = _timestamp_rate(times) if fs is None else fs
    return np.asarray(samples), rate


def read_wfdb(path: Path, channel: int = 0) -> tuple[np.ndarray, float]:
    """Read one channel of a local WFDB record, without loading beat labels."""
    try:
        import wfdb
    except ImportError as error:
        raise ValueError(
            'Install WFDB support with python -m pip install "wfdb>=4.1,<5".'
        ) from error
    if path.suffix in {".hea", ".dat"}:
        path = path.with_suffix("")
    name = str(path)
    try:
        header = wfdb.rdheader(name)
        if not 0 <= channel < header.n_sig:
            raise ValueError(f"Channel must be between 0 and {header.n_sig - 1}.")
        record = wfdb.rdrecord(name, channels=[channel])
    except (IndexError, EOFError) as error:
        raise ValueError(
            f"Incomplete WFDB record {name}. Check the header and signal files."
        ) from error
    return record.p_signal[:, 0], float(record.fs)


def write_signal(path: Path, samples: np.ndarray, fs: float) -> None:
    """Write the synthetic example in the same format the CLI accepts."""
    with path.open("x", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["time_s", "ecg"])
        writer.writerows((i / fs, float(x)) for i, x in enumerate(samples))


def write_beats(path: Path, result: Analysis) -> None:
    """Each RR and rate entry belongs to the interval ending at that beat."""
    rr = result.rr_ms
    with path.open("x", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["sample", "time_s", "rr_ms", "bpm"])
        for i, peak in enumerate(result.peaks):
            beat = [int(peak), f"{peak / result.fs:.9f}"]
            if i:
                interval = rr[i - 1]
                writer.writerow(beat + [f"{interval:.6f}", f"{60000 / interval:.6f}"])
            else:
                writer.writerow(beat + ["", ""])
