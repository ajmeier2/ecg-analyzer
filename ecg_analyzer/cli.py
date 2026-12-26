"""Command-line entry point for local ECG analysis."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from . import __version__
from .core import Analysis, analyze
from .demo import DEMO_FS, demo_signal
from .files import read_csv, read_wfdb, write_beats, write_signal


def _parser() -> argparse.ArgumentParser:
    main = argparse.ArgumentParser(
        prog="ecg-analyzer",
        description="Measure beat timing in one ECG lead. Educational use only.",
    )
    main.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    output = argparse.ArgumentParser(add_help=False)
    output.add_argument("--json", action="store_true", help="print a JSON summary")
    output.add_argument("--beats", type=Path, metavar="FILE", help="export detections as CSV")
    commands = main.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", parents=[output], help="run a 20-second synthetic ECG")
    demo.add_argument(
        "--save-signal", type=Path, metavar="FILE", help="save the input waveform as CSV"
    )
    csv_input = commands.add_parser(
        "analyze", parents=[output], help="read a local CSV with a header"
    )
    csv_input.add_argument("file", type=Path)
    csv_input.add_argument("--column", default="ecg", help="signal column (default: ecg)")
    timing = csv_input.add_mutually_exclusive_group(required=True)
    timing.add_argument("--fs", type=float, metavar="HZ", help="known uniform sampling rate")
    timing.add_argument(
        "--time-column", metavar="NAME", help="infer rate from timestamps in seconds"
    )
    wfdb_input = commands.add_parser("wfdb", parents=[output], help="read a local WFDB record")
    wfdb_input.add_argument("record", type=Path, help="record name or .hea file")
    wfdb_input.add_argument(
        "--channel", type=int, default=0, help="zero-based channel (default: 0)"
    )
    return main


def _display(result: Analysis, as_json: bool) -> None:
    stats = result.summary()
    if as_json:
        print(json.dumps(stats, indent=2, allow_nan=False))
        return
    print(f"{stats['duration_s']:.2f} s at {result.fs:g} Hz")
    print(f"{stats['beats']} beats, {stats['intervals']} RR intervals")
    for key, label, unit in (
        ("mean_bpm", "Mean rate", "bpm"),
        ("mean_rr_ms", "Mean RR", "ms"),
        ("sd_rr_ms", "SD of RR", "ms"),
        ("rmssd_ms", "Raw RR RMSSD", "ms"),
    ):
        value = stats[key]
        display = "n/a" if value is None else f"{value:.2f} {unit}"
        print(f"{label:<15}{display}")
    for warning in result.warnings:
        print(f"Warning: {warning}")


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    save_signal = getattr(args, "save_signal", None)
    paths = [p for p in (save_signal, args.beats) if p is not None]
    try:
        if len({p.resolve() for p in paths}) != len(paths):
            raise ValueError("Choose different files for the signal and beats.")
        for path in paths:
            if path.exists():
                raise ValueError(f"Output already exists: {path}. Choose a new filename.")
            if not path.parent.is_dir():
                raise ValueError(f"Output directory does not exist: {path.parent}.")
        if args.command == "demo":
            samples, _ = demo_signal()
            fs = DEMO_FS
        elif args.command == "wfdb":
            samples, fs = read_wfdb(args.record, args.channel)
        else:
            samples, fs = read_csv(
                args.file, args.column, fs=args.fs, time_column=args.time_column
            )
        result = analyze(samples, fs)
        if save_signal is not None:
            write_signal(save_signal, samples, fs)
        if args.beats is not None:
            write_beats(args.beats, result)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    _display(result, args.json)
    return 0
