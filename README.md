# ECG Analyzer

Find candidate heartbeats in a single ECG lead and measure the time between them.
Read a CSV or WFDB record and export beat times, RR intervals and a JSON summary.
Everything runs locally in Python with NumPy and SciPy.

For education and signal processing only. The tool cannot diagnose a rhythm
or distinguish normal beats from ectopic beats.

## Try it

Use Python 3.9 or newer. Install the [0.1.0 release](https://github.com/ajmeier2/ecg-analyzer/releases/tag/v0.1.0)
in a virtual environment. On macOS or Linux, run

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install "https://github.com/ajmeier2/ecg-analyzer/releases/download/v0.1.0/ecg_analyzer-0.1.0-py3-none-any.whl"
ecg-analyzer demo
```

On Windows PowerShell, use `py -m venv .venv` and activate with `.venv\Scripts\Activate.ps1`
before running the same install and demo commands.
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
| `--time-column time_s` | Infer the rate from timestamps in seconds, including Unix timestamps. Reject non-increasing times or steps more than 5% from the average. |
| `--fs 250` | Treat consecutive rows as evenly spaced at 250 Hz. This ignores any timestamp column and cannot detect dropped rows. |

```sh
ecg-analyzer analyze recording.csv --column "Lead II" --fs 360
```

`--json` writes a summary to the terminal. `--beats` writes a separate table.
Output files must be new. Time starts at zero at the first input sample.
Each interval ends at the beat on its row, so the first row has no RR or rate.

```csv
sample,time_s,rr_ms,bpm
100,0.400000000,,
290,1.160000000,760.000000,78.947368
490,1.960000000,800.000000,75.000000
```

## Analyze a local WFDB recording

If you already have a local record, run `python -m pip install "wfdb>=4.1,<5"`,
then `ecg-analyzer wfdb path/to/record --channel 0 --json`.

Try a recording from the [MIT-BIH Arrhythmia Database](https://physionet.org/content/mitdb/1.0.0/).
The download and scoring scripts live in the source repository. The commands
below install the optional [WFDB](https://wfdb.readthedocs.io/en/latest/io.html)
reader and download record 100 (about 2 MB).

```sh
git clone --branch v0.1.0 https://github.com/ajmeier2/ecg-analyzer.git
cd ecg-analyzer
python -m pip install ".[wfdb]"
python -m benchmarks.mitdb --download --records 100
ecg-analyzer wfdb data/mitdb/100 --channel 0 --json
```

Channels start at zero. The header provides the sampling rate. The analyzer
doesn't read reference annotations or send your files to a server.
The separate benchmark uses annotations for scoring.

## How well does it locate beats?

The benchmark uses the first channel of each MIT-BIH recording, including paced
recordings. Each detection can match one annotated beat within ±150 ms.

| Recordings | Matched | Missed | Extra | Sensitivity | Precision | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 23 development | 47,533 | 114 | 87 | 99.76% | 99.82% | 99.79% |
| 25 held out | 61,342 | 505 | 110 | 99.18% | 99.82% | 99.50% |
| All 48 | 108,875 | 619 | 197 | 99.43% | 99.82% | 99.63% |

Record 208 alone accounted for 167 missed beats. On the 25 held-out
recordings, WFDB GQRS scored 99.55% F1 and WFDB XQRS scored 99.17%.
All three detectors saw the same channel and used the same scoring rules.

**Noise matters.** On two recordings with added electrode motion, ECG
Analyzer's F1 fell from 96.16% at 12 dB to 38.18% at −6 dB. The scores
describe beat timing on these datasets. They don't establish clinical
accuracy or the reliability of variability estimates.

[Methods and results](https://github.com/ajmeier2/ecg-analyzer/tree/main/benchmarks) · [Detector comparison](https://github.com/ajmeier2/ecg-analyzer/blob/main/benchmarks/comparison.csv) · [Noise test](https://github.com/ajmeier2/ecg-analyzer/blob/main/benchmarks/noise.csv)

## Python API

```python
from ecg_analyzer import analyze
from ecg_analyzer.demo import demo_signal

samples, known_peaks = demo_signal()
result = analyze(samples, fs=250)

print(result.peaks[:5])  # [100 290 490 700 900]
print(result.rr_ms[:4])  # [760. 800. 840. 800.]
print(result.summary())  # 25 beats, 75 bpm, 40 ms raw RR RMSSD
```

`analyze` accepts one uniformly sampled lead of at least two seconds, sampled at
100–2000 Hz. Indices start at zero.

## How to interpret the output

The [detector](https://github.com/ajmeier2/ecg-analyzer/blob/main/ecg_analyzer/core.py) looks for bursts of energy in the 6–22 Hz
band. It uses a 90 ms window and adjusts its threshold to the local signal.
It then searches within 80 ms of each candidate for the largest absolute
deflection in a wider 2–35 Hz band. This also works with inverted leads.
Forward and backward filtering requires the recording to be available offline.

RR is the elapsed time between successive detected peaks. Mean rate is 60,000
divided by mean RR in milliseconds, spanning the first detection through the last.
Gaps longer than twice the median RR raise a warning, including at the edges
of a recording. These warnings cannot catch every signal problem.
SD uses the sample standard deviation.
RMSSD is the root mean square of differences between successive RR intervals.
Undefined statistics appear as `n/a` in text, `null` in JSON and `None` in Python.

The tool uses **all** detected intervals, including unusually short or long ones.
It can miss closely spaced beats, count artifacts or choose a different part
of a complex when its shape changes. [Extra or missed beats can distort RMSSD](https://pmc.ncbi.nlm.nih.gov/articles/PMC9157524/).
Inspect the original trace before interpreting the numbers.

## Tests

Run `python -m unittest discover -v` from the repository root. Tests use
synthetic signals and temporary files, so they work offline. Install the
`wfdb` extra to include the two-channel file test.

## Contribute

See the [contribution guide](https://github.com/ajmeier2/ecg-analyzer/blob/main/CONTRIBUTING.md)
for setup and testing. To [report a problem](https://github.com/ajmeier2/ecg-analyzer/issues/new/choose),
use the demo or identify a public recording by its record ID and time range.
Keep private recordings and identifying details out of public issues.

The code uses the [MIT license](https://github.com/ajmeier2/ecg-analyzer/blob/main/LICENSE).
If you use it in research, [cite the software](https://github.com/ajmeier2/ecg-analyzer/blob/main/CITATION.cff)
and credit the datasets separately. The benchmark datasets have their own licenses.
