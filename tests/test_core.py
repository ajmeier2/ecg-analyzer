import unittest

import numpy as np

from ecg_analyzer import Analysis, analyze
from ecg_analyzer.demo import DEMO_FS, demo_signal


class DetectorTests(unittest.TestCase):
    def test_demo_timing_and_metrics(self):
        samples, centers = demo_signal()
        result = analyze(samples, DEMO_FS)
        np.testing.assert_array_equal(result.peaks, centers)
        summary = result.summary()
        self.assertEqual(summary["duration_s"], 20)
        self.assertEqual(summary["beats"], 25)
        self.assertEqual(summary["intervals"], 24)
        self.assertAlmostEqual(summary["mean_rr_ms"], 800)
        self.assertAlmostEqual(summary["mean_bpm"], 75)
        self.assertAlmostEqual(summary["rmssd_ms"], 40)
        self.assertEqual(summary["warnings"], [])

    def test_rates_polarities_and_units(self):
        for fs in (100, 125, 256, 360, 500, 1000, 2000):
            samples, centers = demo_signal(fs)
            for gain in (-1.0, 0.001, 1000.0):
                with self.subTest(rate=fs, gain=gain):
                    result = analyze(samples * gain + 1.2, fs)
                    np.testing.assert_allclose(result.peaks, centers, atol=1, rtol=0)

    def test_noise_and_baseline_drift(self):
        x, centers = demo_signal()
        t = np.arange(len(x)) / DEMO_FS
        noise = np.random.default_rng(15).normal(scale=0.04, size=x.size)
        x += np.sin(2 * np.pi * 0.5 * t) + noise
        before = x.copy()
        np.testing.assert_allclose(analyze(x, DEMO_FS).peaks, centers, atol=2, rtol=0)
        np.testing.assert_array_equal(x, before)

    def test_flat_and_noise_only_signals(self):
        for x in [
            np.full(5000, -5.0),
            np.zeros(5000),
            np.random.default_rng(4).normal(size=5000),
        ]:
            summary = analyze(x, 250).summary()
            self.assertEqual(summary["beats"], 0)
            self.assertIsNone(summary["mean_bpm"])
            self.assertIsNone(summary["rmssd_ms"])
            self.assertTrue(summary["warnings"])

    def test_invalid_signals_and_rates(self):
        for fs in (0, 99, 2001, np.nan, np.inf):
            with self.subTest(fs=fs), self.assertRaisesRegex(ValueError, "Sampling rate"):
                analyze(np.zeros(500), fs)
        for x in (
            [],
            np.zeros(499),
            np.zeros((500, 2)),
            np.full(500, np.nan),
            np.full(500, np.inf),
        ):
            with self.assertRaises(ValueError):
                analyze(x, 250)

    def test_unrecorded_edges_raise_a_warning(self):
        x, _ = demo_signal()
        for y in (np.r_[np.zeros(5000), x], np.r_[x, np.zeros(5000)]):
            result = analyze(y, DEMO_FS)
            self.assertIn("start or end", result.warnings[0])
            self.assertEqual(result.summary()["mean_bpm"], 75)

    def test_warn_about_a_gap_without_inventing_beats(self):
        x, _ = demo_signal()
        x[1900:3000] = 0
        result = analyze(x, DEMO_FS)
        self.assertTrue(result.warnings)
        self.assertGreater(result.rr_ms.max(), 3000)


class IntervalTests(unittest.TestCase):
    def test_rate_uses_elapsed_time_and_sd_uses_sample_denominator(self):
        result = Analysis(200, 1000, np.array([40, 140, 340, 640]))
        np.testing.assert_array_equal(result.rr_ms, [500, 1000, 1500])
        stats = result.summary()
        self.assertEqual(stats["mean_bpm"], 60)
        self.assertEqual(stats["sd_rr_ms"], 500)
        self.assertEqual(stats["rmssd_ms"], 500)

    def test_too_few_intervals(self):
        for peaks in ([], [10], [10, 210]):
            stats = Analysis(200, 500, np.array(peaks, dtype=int)).summary()
            self.assertIsNone(stats["rmssd_ms"])
            self.assertIsNone(stats["sd_rr_ms"])
            self.assertEqual(stats["mean_bpm"], 60 if len(peaks) == 2 else None)
