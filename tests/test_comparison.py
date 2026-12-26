import csv
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks.compare import NOISE_PAIRS, compare, detect, evaluate, score_noisy_intervals
from benchmarks.mitdb import Score, write_csv
from ecg_analyzer.demo import DEMO_FS, demo_signal


class ComparisonTests(unittest.TestCase):
    def test_noise_schedule_has_no_clean_minutes_or_cross_boundary_matches(self):
        # At 100 Hz even a one-sample separation can straddle a boundary.
        minute = 6000
        first, stop, second = 5 * minute, 7 * minute, 9 * minute
        reference = np.array([first - 1, first, stop - 1, stop, second, second + 20])
        detected = np.array([first - 1, stop - 1, stop, second + 4, second + 20])
        score = score_noisy_intervals(reference, detected, 100, second + 20)
        self.assertEqual((score.reference, score.detected), (3, 2))
        np.testing.assert_allclose(score.errors_ms, [0, 40])
        with self.assertRaisesRegex(ValueError, "five minutes"):
            score_noisy_intervals(reference, detected, 100, first)

    def test_noise_schedule_includes_last_partial_interval(self):
        times = np.arange(31) * 60 * 360
        score = score_noisy_intervals(times, times, 360, 650000)
        # Six full two-minute windows, then minute 29 through the end at 30:05.
        self.assertEqual(score.reference, 14)
        self.assertEqual(score.metrics()["f1"], 1)

    @patch("benchmarks.compare.read_reference")
    @patch("benchmarks.compare.detect")
    @patch("benchmarks.compare.read_wfdb")
    def test_same_channel_and_reference_for_every_method(self, reader, detectors, reference):
        samples = np.zeros(2000)
        path = Path("100")
        reader.return_value = samples, 360
        detectors.return_value = {"a": np.array([42, 325]), "b": np.array([42])}

        def load_after_detection(record):
            detectors.assert_called_once_with(samples, 360)
            self.assertEqual(record, path)
            return np.array([45, 320])

        reference.side_effect = load_after_detection
        scores = evaluate(path, noisy_only=False)
        reader.assert_called_once_with(path, channel=0)
        reference.assert_called_once_with(path)
        self.assertEqual(scores["a"].metrics()["tp"], 2)
        self.assertEqual(scores["b"].metrics()["fn"], 1)

    @patch("benchmarks.compare.evaluate")
    def test_each_noise_level_pools_only_its_pair(self, evaluator):
        def fake_score(path, *, noisy_only):
            self.assertTrue(noisy_only)
            n = 1 if path.name.startswith("118") else 3
            return {"example": Score(n, 1, np.array([0]))}

        evaluator.side_effect = fake_score
        with redirect_stdout(io.StringIO()):
            rows = compare("nstdb", Path("data"))
        self.assertEqual(evaluator.call_count, 12)
        self.assertEqual(len(rows), 18)
        self.assertEqual([row["record"] for row in rows[-6:]], list(NOISE_PAIRS))
        for row in rows[-6:]:
            self.assertEqual(row["reference"], 4)
            self.assertAlmostEqual(row["f1"], 2 / 3)

    def test_csv_is_exclusive_and_keeps_missing_values_blank(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "out.csv"
            write_csv(path, [{"f1": 2 / 3, "precision": None}])
            with self.assertRaises(FileExistsError):
                write_csv(path, [{"f1": 0}])
            with path.open(newline="") as file:
                self.assertEqual(
                    list(csv.DictReader(file)), [{"f1": "0.666667", "precision": ""}]
                )

    @unittest.skipUnless(find_spec("wfdb"), "requires the optional WFDB extra")
    def test_real_detectors_run_offline_on_synthetic_input(self):
        signal, _ = demo_signal()
        samples = np.tile(signal, 3)
        before = samples.copy()
        predictions = detect(samples, DEMO_FS)
        np.testing.assert_array_equal(samples, before)
        self.assertEqual(set(predictions), {"ecg-analyzer", "xqrs", "gqrs"})
        for name, peaks in predictions.items():
            with self.subTest(name=name):
                self.assertGreater(len(peaks), 0)
                self.assertTrue(np.all(np.diff(peaks) > 0))
                self.assertTrue(np.all((peaks >= 0) & (peaks < len(samples))))
