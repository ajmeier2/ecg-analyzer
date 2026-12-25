# ECG Analyzer

Find candidate heartbeats in a single ECG lead and measure the time between them.
The detector runs locally in Python using NumPy and SciPy.

## Try it

From the root of this repository, with Python 3.9 or newer:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

On Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`.

```python
from ecg_analyzer import analyze
from ecg_analyzer.demo import demo_signal

samples, known_peaks = demo_signal()
result = analyze(samples, fs=250)

print(result.peaks[:5])       # [100 290 490 700 900]
print(result.rr_ms[:4])       # [760. 800. 840. 800.]
print(result.summary())        # 25 beats, 75 bpm, 40 ms raw RR RMSSD
```

`analyze` accepts one uniformly sampled lead of at least two seconds, sampled at
100–2000 Hz. Indices start at zero. The 20-second example is synthetic.

The detector finds bursts of energy in a filtered signal and refines the timing
at a nearby voltage extremum. Mean rate is 60,000 divided by mean RR in milliseconds.
SD uses the sample standard deviation. RMSSD is the root mean square of differences
between successive intervals. Undefined statistics are returned as `None`.

This is an educational signal-processing tool. It cannot diagnose a rhythm,
distinguish normal from ectopic beats or guarantee reliable detections in noise.
All intervals are included. Extra and missed beats can distort the results.

Run the offline tests with `python -m unittest discover -v`.
