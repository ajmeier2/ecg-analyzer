"""Locate QRS complexes and summarize intervals between successive detections."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import signal
from scipy.ndimage import uniform_filter1d


@dataclass(frozen=True)
class Analysis:
    """Beat locations are zero-based sample indices in the original signal."""

    fs: float
    sample_count: int
    peaks: np.ndarray
    warnings: tuple[str, ...] = ()

    @property
    def rr_ms(self) -> np.ndarray:
        return np.diff(self.peaks) * (1000.0 / self.fs)

    def summary(self) -> dict:
        """Use all detections. No assumption is made about which beats are normal."""
        rr = self.rr_ms
        mean = float(rr.mean()) if rr.size else None
        return {
            "sample_rate_hz": self.fs,
            "samples": self.sample_count,
            "duration_s": self.sample_count / self.fs,
            "beats": len(self.peaks),
            "intervals": len(rr),
            "mean_bpm": 60000 / mean if mean is not None else None,
            "mean_rr_ms": mean,
            "sd_rr_ms": float(rr.std(ddof=1)) if rr.size >= 2 else None,
            "rmssd_ms": float(np.sqrt(np.mean(np.diff(rr) ** 2))) if rr.size >= 2 else None,
            "warnings": list(self.warnings),
        }


def _bandpass(x: np.ndarray, fs: float, low: float, high: float, order: int) -> np.ndarray:
    sos = signal.butter(order, [low, high], btype="bandpass", fs=fs, output="sos")
    return signal.sosfiltfilt(sos, x)


def _candidates(envelope: np.ndarray, fs: float) -> np.ndarray:
    # Overlapping eight-second windows adapt to changes in lead amplitude.
    # Reflect at the ends so a short trace has the same window geometry.
    step = round(4 * fs)
    padded = np.pad(envelope, step, mode="reflect")
    blocks = np.lib.stride_tricks.sliding_window_view(padded, 2 * step)[::step]
    background, strong = np.percentile(blocks, [50, 96], axis=1)
    centers = np.arange(len(blocks)) * step
    samples = np.arange(len(envelope))
    floor = np.interp(samples, centers, background)
    level = np.interp(samples, centers, strong)

    # A height relative to the local noise floor suppresses detections in
    # sustained noise. The small absolute floor rejects filter roundoff.
    height = np.maximum(floor + 0.38 * (level - floor), 2.5 * floor)
    height[level < 2.25 * floor] = np.inf
    ids, _ = signal.find_peaks(
        envelope,
        height=np.maximum(height, 1e-7),
        prominence=0.2 * level,
        distance=0.22 * fs,
        wlen=round(1.4 * fs),
    )
    return ids


def _detect(x: np.ndarray, fs: float) -> np.ndarray:
    # Normalize before squaring so the detector is independent of voltage units.
    scale = np.max(np.abs(x))
    if scale == 0 or x.min() == x.max():
        return np.empty(0, dtype=int)
    x = x / scale
    x -= np.median(x)
    filtered = _bandpass(x, fs, 6, 22, order=3)
    energy = uniform_filter1d(filtered**2, size=round(0.09 * fs))
    envelope = np.sqrt(np.maximum(energy, 0))
    ids = _candidates(envelope, fs)

    # A wider passband preserves sharp extrema. Use magnitude for inverted leads.
    detail = np.abs(_bandpass(x, fs, 2, 35, order=2))
    radius = round(0.08 * fs)
    peaks: list[int] = []
    strengths: list[float] = []
    for center in ids:
        start = max(0, center - radius)
        peak = start + int(detail[start : center + radius + 1].argmax())
        # Refinement can move two neighboring detections closer together.
        if peaks and peak - peaks[-1] < 0.2 * fs:
            if envelope[center] <= strengths[-1]:
                continue
            peaks.pop()
            strengths.pop()
        peaks.append(peak)
        strengths.append(envelope[center])
    return np.asarray(peaks, dtype=int)


def analyze(samples, fs: float) -> Analysis:
    """Analyze a uniformly sampled, single-channel signal with fs in Hz."""
    fs = float(fs)
    if not 100 <= fs <= 2000:
        raise ValueError("Sampling rate must be between 100 and 2000 Hz.")
    x = np.asarray(samples, dtype=float)
    if x.ndim != 1:
        raise ValueError("Supply exactly one ECG channel as a one-dimensional array.")
    if x.size < 2 * fs:
        raise ValueError("Supply at least two seconds of signal.")
    if not np.isfinite(x).all():
        raise ValueError("Signal contains missing or non-finite samples.")

    peaks = _detect(x, fs)
    warnings = []
    if len(peaks) < 3:
        warnings.append("Fewer than three beats detected. Check the signal and sample rate.")
    else:
        intervals = np.diff(peaks)
        limit = 2 * np.median(intervals)
        if max(peaks[0], len(x) - 1 - peaks[-1]) > limit:
            warnings.append(
                "Long gap at the start or end. The rate covers only the first to last detection."
            )
        if intervals.max() > limit:
            warnings.append(
                "Long gap between detections. Inspect the trace before using RR statistics."
            )
    return Analysis(fs, len(x), peaks, tuple(warnings))
