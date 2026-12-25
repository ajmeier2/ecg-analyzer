# ECG Analyzer

Find candidate heartbeats in a single ECG lead and measure the time between them.
The detector runs locally in Python using NumPy and SciPy.

## Try it

Use Python 3.9 or newer. On macOS or Linux, run

```sh
git clone https://github.com/ajmeier2/ecg-analyzer.git
cd ecg-analyzer
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
ecg-analyzer demo
```

On Windows PowerShell, use `py -m venv .venv` and activate with `.venv\Scripts\Activate.ps1`.
The demo runs offline and generates a 20-second synthetic ECG with known beat times.

```text
20.00 s at 250 Hz
25 beats, 24 RR intervals
Mean rate      75.00 bpm
Mean RR        800.00 ms
SD of RR       28.89 ms
Raw RR RMSSD   40.00 ms
```

## Analyze a CSV

Create a sample file, read it back and export the detected beats.

```sh
ecg-analyzer demo --save-signal example.csv
ecg-analyzer analyze example.csv --time-column time_s --beats beats.csv --json
```

Use a comma-separated file with a header and one row per sample. The default
signal column is `ecg`. Choose a different one with `--column`.
Supply exactly one timing option.

| Option | Meaning |
| --- | --- |
| `--time-column time_s` | Infer the rate from timestamps in seconds. Reject non-increasing times or steps more than 5% from the average. |
| `--fs 250` | Treat consecutive rows as evenly spaced at 250 Hz. This ignores any timestamp column and cannot detect dropped rows. |

```sh
ecg-analyzer analyze recording.csv --column "Lead II" --fs 360
```

`--json` writes a summary to the terminal. `--beats` writes a separate table.
Output files must be new. Time starts at zero at the first input sample.
Each interval ends at the beat on its row, so the first two interval fields are empty.

```csv
sample,time_s,rr_ms,bpm
100,0.400000000,,
290,1.160000000,760.000000,78.947368
490,1.960000000,800.000000,75.000000
```

## Analyze a local WFDB recording

Try a recording from the [MIT-BIH Arrhythmia Database](https://physionet.org/content/mitdb/1.0.0/).
Install the optional [WFDB](https://wfdb.readthedocs.io/en/latest/io.html) reader.
The second command downloads and scores record 100 (about 2 MB).

```sh
python -m pip install -e ".[wfdb]"
python -m benchmarks.mitdb --download --records 100
ecg-analyzer wfdb data/mitdb/100 --channel 0 --json
```

Channels start at zero. The header provides the sampling rate. The analyzer
doesn't read reference annotations or send your files to a server.
The separate [benchmark](benchmarks/README.md) uses annotations for scoring.

## Python API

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
100–2000 Hz. Indices start at zero.

## How to interpret the output

The detector finds bursts of energy in a filtered signal and refines the timing
at a nearby voltage extremum. Mean rate is 60,000 divided by mean RR in milliseconds.
SD uses the sample standard deviation. RMSSD is the root mean square of differences
between successive intervals. Undefined statistics are returned as `None`.

This is an educational signal-processing tool. It cannot diagnose a rhythm,
distinguish normal from ectopic beats or guarantee reliable detections in noise.
All intervals are included. Extra and missed beats can distort the results.

## Tests

Run `python -m unittest discover -v` from the repository root. Tests use
synthetic signals and temporary files, so they work offline. Install the
`wfdb` extra to include the two-channel file test.
