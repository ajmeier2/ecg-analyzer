import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from ecg_analyzer import analyze
from ecg_analyzer.demo import DEMO_FS, demo_signal
from ecg_analyzer.files import read_wfdb

try:
    import wfdb
except ImportError:
    wfdb = None


class WfdbTests(unittest.TestCase):
    def test_optional_dependency_message(self):
        with (
            patch.dict(sys.modules, {"wfdb": None}),
            self.assertRaisesRegex(ValueError, 'pip install "wfdb>=4.1,<5"'),
        ):
            read_wfdb(Path("test"))

    @unittest.skipIf(wfdb is None, "install the wfdb extra for file round trips")
    def test_empty_header_gives_a_readable_error(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "empty.hea"
            path.touch()
            with self.assertRaises(ValueError):
                read_wfdb(path)

    @unittest.skipIf(wfdb is None, "install the wfdb extra for file round trips")
    def test_selects_requested_channel_and_reads_rate(self):
        samples, known = demo_signal()
        with tempfile.TemporaryDirectory() as root:
            wfdb.wrsamp(
                record_name="pair",
                fs=DEMO_FS,
                units=["mV", "mV"],
                sig_name=["I", "II"],
                p_signal=np.column_stack([samples, -samples]),
                fmt=["16", "16"],
                write_dir=root,
            )
            path = Path(root) / "pair"
            signal, fs = read_wfdb(path.with_suffix(".hea"), channel=1)
            self.assertEqual(fs, DEMO_FS)
            np.testing.assert_allclose(signal, -samples, atol=0.0001)
            np.testing.assert_array_equal(analyze(signal, fs).peaks, known)
            for channel in (-1, 2):
                with self.assertRaisesRegex(ValueError, "Channel"):
                    read_wfdb(path, channel)
