import hashlib
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks.download import download
from benchmarks.mitdb import BEAT_LABELS, RECORDS, match, pool


class ScoringTests(unittest.TestCase):
    def test_dataset_partition(self):
        self.assertEqual(len(set(RECORDS)), 48)
        self.assertEqual(sum(r.startswith("1") for r in RECORDS), 23)
        self.assertEqual(sum(r.startswith("2") for r in RECORDS), 25)
        self.assertTrue(set("NV/AQf").issubset(BEAT_LABELS))
        self.assertTrue(BEAT_LABELS.isdisjoint("+~![]x|"))

    def test_tolerance_includes_exactly_150_ms_in_both_directions(self):
        score = match(np.array([100, 400, 700, 1000]), np.array([46, 454, 645, 1055]), 360)
        self.assertEqual(score.metrics()["tp"], 2)
        self.assertEqual(score.metrics()["fn"], 2)
        self.assertEqual(score.metrics()["fp"], 2)
        np.testing.assert_allclose(score.errors_ms, [150, 150])

    def test_one_detection_cannot_match_two_references_or_vice_versa(self):
        two = np.array([100, 120])
        one = np.array([110])
        self.assertEqual(match(two, one, 100).metrics()["fn"], 1)
        self.assertEqual(match(one, two, 100).metrics()["fp"], 1)
        # Pairing 110 with 125 would prevent the second match.
        self.assertEqual(
            match(np.array([100, 125]), np.array([110, 140]), 100).metrics()["tp"], 2
        )

    def test_empty_inputs_and_unsorted_beats(self):
        empty = np.array([], dtype=int)
        reference = np.array([200])
        self.assertIsNone(match(empty, empty, 360).metrics()["f1"])
        self.assertIsNone(match(reference, empty, 360).metrics()["precision"])
        self.assertEqual(match(reference, empty, 360).metrics()["sensitivity"], 0)
        with self.assertRaisesRegex(ValueError, "sorted"):
            match(np.array([300, 200]), empty, 360)

    def test_pool_uses_beat_counts_rather_than_averaging_f1(self):
        beats = np.array([10, 110, 210])
        one = match(beats, beats, 250)
        two = match(beats[:1], np.array([]), 250)
        pooled = pool([one, two]).metrics()
        self.assertAlmostEqual(pooled["f1"], 6 / 7)
        self.assertEqual(pooled["sensitivity"], 0.75)
        self.assertEqual(pooled["precision"], 1)


class DownloadTests(unittest.TestCase):
    @patch("benchmarks.download.fetch")
    def test_checksums_and_reuse(self, fetch):
        payload = b"test"
        digest = hashlib.sha256(payload).hexdigest()
        manifest = "".join(f"{digest} 100.{ext}\n" for ext in ("hea", "dat", "atr")).encode()
        fetch.side_effect = lambda db, key: manifest if key == "SHA256SUMS.txt" else payload
        with tempfile.TemporaryDirectory() as root, redirect_stdout(io.StringIO()):
            directory = Path(root)
            download(directory, ["100"])
            self.assertEqual(fetch.call_count, 4)
            download(directory, ["100"])
            self.assertEqual(fetch.call_count, 5)
            path = directory / "100.dat"
            path.write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "Checksum"):
                download(directory, ["100"])
            self.assertEqual(path.read_bytes(), b"other")

    @patch("benchmarks.download.fetch")
    def test_rejects_unrelated_records_before_downloading(self, fetch):
        for database, record in [
            ("other", "100"),
            ("mitdb", "../100"),
            ("mitdb", "１１８"),
            ("nstdb", "118e03"),
            ("nstdb", "em"),
        ]:
            with self.subTest(database=database, record=record), self.assertRaises(ValueError):
                download(Path("unused"), [record], database=database)
        fetch.assert_not_called()
