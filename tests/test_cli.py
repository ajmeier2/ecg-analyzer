import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from ecg_analyzer import __version__
from ecg_analyzer.cli import main


class CommandTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.signal = self.root / "recording.csv"
        self.beats = self.root / "beats.csv"

    def invoke(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(list(map(str, args))), 0)
        return out.getvalue()

    def assert_error(self, pattern, *args):
        err = io.StringIO()
        with redirect_stderr(err), self.assertRaises(SystemExit) as raised:
            main(list(map(str, args)))
        self.assertEqual(raised.exception.code, 2)
        self.assertRegex(err.getvalue(), pattern)

    def test_version_matches_python_api(self):
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit) as raised:
            main(["--version"])
        self.assertEqual(raised.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), f"ecg-analyzer {__version__}")

    def test_round_trip_demo(self):
        expected = self.invoke("demo", "--json", "--save-signal", self.signal)
        actual = self.invoke(
            "analyze", self.signal, "--time-column", "time_s", "--beats", self.beats, "--json"
        )
        self.assertEqual(json.loads(actual), json.loads(expected))
        with self.beats.open(newline="") as table:
            rows = list(csv.DictReader(table))
        self.assertEqual(len(rows), 25)
        self.assertEqual(rows[0]["sample"], "100")
        self.assertEqual(float(rows[0]["time_s"]), 0.4)
        self.assertEqual(rows[0]["rr_ms"], "")
        self.assertEqual(rows[0]["bpm"], "")
        self.assertEqual(float(rows[1]["rr_ms"]), 760)
        self.assertAlmostEqual(float(rows[1]["bpm"]), 60000 / 760, places=5)

    def test_explicit_rate_and_renamed_column(self):
        self.invoke("demo", "--save-signal", self.signal)
        csv_text = self.signal.read_text().replace("time_s,ecg", '\ufefftime_s,"Lead II"')
        self.signal.write_text(csv_text)
        result = self.invoke("analyze", self.signal, "--fs", 250, "--column", "Lead II")
        self.assertIn("25 beats", result)
        self.assertIn("75.00 bpm", result)

    def test_timestamps_in_seconds_can_start_above_zero(self):
        self.signal.write_text("t,ecg\n" + "".join(f"{1000 + i / 100},0\n" for i in range(250)))
        stats = json.loads(self.invoke("analyze", self.signal, "--time-column", "t", "--json"))
        self.assertEqual(stats["sample_rate_hz"], 100)
        self.assertEqual(stats["beats"], 0)
        self.assertIsNone(stats["mean_bpm"])
        self.assertTrue(stats["warnings"])

    def test_short_unix_timestamp_recordings_preserve_nominal_rate(self):
        for rate in (100, 360, 500, 2000):
            with self.subTest(rate=rate):
                rows = (f"{1700000000 + i / rate},0\n" for i in range(2 * rate))
                self.signal.write_text("t,ecg\n" + "".join(rows))
                data = self.invoke("analyze", self.signal, "--time-column", "t", "--json")
                self.assertEqual(json.loads(data)["sample_rate_hz"], rate)

    def test_genuine_fractional_rate_is_not_rounded_to_integer(self):
        rows = (f"{i / 250.5},0\n" for i in range(600))
        self.signal.write_text("t,ecg\n" + "".join(rows))
        stats = json.loads(self.invoke("analyze", self.signal, "--time-column", "t", "--json"))
        self.assertAlmostEqual(stats["sample_rate_hz"], 250.5)

    def test_bad_clock(self):
        for times, message in [
            ("0,0\n0.1,0\n0.1,0\n", "increase"),
            ("2,0\n1,0\n", "increase"),
            ("0,0\n0.004,0\n0.012,0\n", "uneven"),
            ("0,0\nnan,0\n", "finite"),
            ("0,0\n", "two timestamps"),
        ]:
            with self.subTest(clock=times):
                self.signal.write_text("t,ecg\n" + times)
                self.assert_error(message, "analyze", self.signal, "--time-column", "t")

    def test_invalid_csv_is_never_silently_shortened(self):
        for text, message in [
            ("", "header"),
            ("ecg,ecg\n1,2\n", "unique"),
            ("voltage\n1\n", "Missing column"),
            ("ecg\n1\n\n2\n", "Line 3"),
            ("ecg,t\n,1\n", "Line 2"),
            ("ecg\nnan\n", "finite"),
            ("ecg\ninf\n", "finite"),
            ("ecg\nfoo\n", "finite"),
            ("ecg,t\n1,2,3\n", "2 fields"),
        ]:
            with self.subTest(csv=text):
                self.signal.write_text(text)
                self.assert_error(
                    message, "analyze", self.signal, "--fs", 250, "--beats", self.beats
                )
                self.assertFalse(self.beats.exists())

    def test_no_overwrites_or_duplicate_output_names(self):
        self.assert_error(
            "different files", "demo", "--save-signal", self.beats, "--beats", self.beats
        )
        self.assertFalse(self.beats.exists())
        self.beats.write_text("keep me")
        self.assert_error(
            "already exists", "demo", "--save-signal", self.signal, "--beats", self.beats
        )
        self.assertEqual(self.beats.read_text(), "keep me")
        self.assertFalse(self.signal.exists())

    def test_use_one_time_source_and_separate_columns(self):
        self.assert_error("required", "analyze", self.signal)
        self.assert_error(
            "not allowed", "analyze", self.signal, "--fs", 250, "--time-column", "t"
        )
        self.assert_error("different columns", "analyze", self.signal, "--time-column", "ecg")
