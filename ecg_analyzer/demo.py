"""Deterministic test waveform with known timing, unrelated to any patient."""

import numpy as np

DEMO_FS = 250


def demo_signal(fs: int = DEMO_FS) -> tuple[np.ndarray, np.ndarray]:
    """Return a 20-second signal and the indices of its 25 synthetic R peaks."""
    intervals = np.tile([0.76, 0.8, 0.84, 0.8], 6)
    centers = 0.4 + np.cumsum(np.r_[0, intervals])
    t = np.arange(20 * fs) / fs
    x = 0.13 * np.sin(2 * np.pi * 0.26 * t) + 0.01 * np.sin(2 * np.pi * 41 * t)
    for center in centers:
        for offset, width, height in (
            (-0.18, 0.035, 0.12),
            (-0.035, 0.011, -0.14),
            (0, 0.012, 1),
            (0.032, 0.013, -0.23),
            (0.25, 0.055, 0.25),
        ):
            x += height * np.exp(-0.5 * ((t - center - offset) / width) ** 2)
    return x, np.rint(centers * fs).astype(int)
