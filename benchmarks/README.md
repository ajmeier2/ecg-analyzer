# MIT-BIH beat detection benchmark

Run from the repository root. A single record takes about 2 MB. All 48 take
about 94 MB. The downloader checks each header, signal and annotation file
against PhysioNet's SHA-256 manifest, including files it reuses.

```sh
python -m pip install ".[wfdb]"
python -m benchmarks.mitdb --download --records 100
python -m benchmarks.mitdb --download --csv my-results.csv
```

If the files are already on disk, omit `--download` for offline use. The
default folder is `data/mitdb`. Use `--data PATH` to point to another
directory with the same filename layout. Choose a new output filename each time.

## Compare three detectors

```sh
python -m benchmarks.compare mitdb --download --csv my-comparison.csv
python -m benchmarks.compare nstdb --download --csv my-noise.csv
```

Both commands run ECG Analyzer and the Python implementations of
[WFDB XQRS and GQRS](https://wfdb.readthedocs.io/en/latest/processing.html).
Each gets a fresh copy of the entire first channel in physical units and
the same sampling rate. Use the default detector parameters, including
XQRS learning. Keep each implementation's returned sample locations, with
no shift, postprocessing or external calibration. Read reference labels
only after all three detectors finish. Timing offsets can reflect differences
in which point on the QRS complex each algorithm marks.

- `mitdb` uses the full recordings and the protocol below. The development
  split describes ECG Analyzer only. It says nothing about the data that
  informed the WFDB implementations.
- `nstdb` uses the 12 ECG recordings in the [MIT-BIH Noise Stress Test Database](https://physionet.org/content/nstdb/1.0.0/).
  It downloads about 25 MB to `data/nstdb`. These are repeated versions of
  development records 118 and 119 with six levels of electrode motion noise.
  Skip the three noise-only files. Score each noisy interval separately,
  starting at minutes 5, 9, 13, 17, 21, 25 and 29. Keep two minutes per
  interval, truncating the last one at the recording end. Include the start
  and exclude the end for both reference beats and detections. A detection
  in a clean segment cannot match a reference beat in a noisy segment.
  Pool the two source records separately for each signal-to-noise ratio
  (SNR). This stress test reuses two signals and cannot establish
  performance on a new population.

## Comparison results

Run with [benchmark code at 65e0a1d](https://github.com/ajmeier2/ecg-analyzer/commit/65e0a1df629407d8b117b0a51df4d050196ea8a5),
Python 3.13.5, NumPy 2.5.5, SciPy 1.18.1 and WFDB 4.3.1. The
[full comparison](comparison.csv) includes every record and pooled counts.
The ECG Analyzer rows reproduce the original [single-detector results](results.csv).

| Detector | F1, 23 development | F1, 25 held out | F1, all 48 | Missed, all | Extra, all |
| --- | ---: | ---: | ---: | ---: | ---: |
| ECG Analyzer | 99.79% | 99.50% | 99.63% | 619 | 197 |
| WFDB XQRS | 99.36% | 99.17% | 99.25% | 872 | 768 |
| WFDB GQRS | 99.60% | 99.55% | 99.57% | 140 | 800 |

On the 25 held-out records, GQRS missed 88 beats and produced 465 extra
detections. ECG Analyzer missed 505 and produced 110 extra detections.
These different error patterns can yield similar F1 scores.

### Added electrode motion

Each row below covers the same 1,856 reference beats from two source
records. Lower SNR means stronger noise. The [noise results](noise.csv)
also give counts and timing errors per record and detector.

| SNR | ECG Analyzer F1 | XQRS F1 | GQRS F1 |
| ---: | ---: | ---: | ---: |
| 24 dB | 100.00% | 99.95% | 98.51% |
| 18 dB | 99.95% | 99.95% | 89.25% |
| 12 dB | 96.16% | 96.45% | 77.14% |
| 6 dB | 83.78% | 82.06% | 65.92% |
| 0 dB | 54.68% | 68.38% | 57.43% |
| −6 dB | 38.18% | 56.36% | 52.34% |

At −6 dB, ECG Analyzer missed 1,179 reference beats and produced 1,013
extra detections. Even a plausible total beat count can hide large errors
in the individual intervals. No single SNR value here defines a safe cutoff.

## Original single-detector run

The [results table](results.csv) was produced at
[`db7ba61`](https://github.com/ajmeier2/ecg-analyzer/commit/db7ba614d2eaff22604e6d7d7f827bb4217b373f)
with Python 3.13.5, NumPy 2.5.5, SciPy 1.18.1 and WFDB 4.3.1. A clean install
with Python 3.9.6, NumPy 2.0.2, SciPy 1.13.1 and WFDB 4.3.1 reproduced the CSV
byte for byte.

Across all 109,494 reference beats, there were 108,875 matches, 619 misses
and 197 extra detections. For matched pairs the median absolute timing error
was 2.78 ms and the 95th percentile was 11.11 ms. Errors were concentrated
in a few recordings. Record 208 had the lowest F1 (97.06%) with 167 missed
beats. Record 207 had the most extra detections (79).

## Protocol

- Use [MIT-BIH Arrhythmia Database 1.0.0](https://physionet.org/content/mitdb/1.0.0/).
  Each record is analyzed independently from beginning to end, including
  the first five minutes. Use the first channel at 360 Hz, even if another
  channel has cleaner beats. Include all 48 records, including paced recordings.
- Development used the 23 records numbered 100–124. The 25 records
  numbered 200–234 were reserved for evaluation after fixing the detector.
  Both groups come from the same database, so this is an internal evaluation.
  See [the record list](mitdb.py) for the exact split.
- Detect peaks from the signal before loading the `.atr` reference.
  Keep the [WFDB beat codes](https://physionet.org/physiotools/wpg/wpg_36.htm),
  including unclassifiable beats. Ignore rhythm changes, noise flags, flutter
  waves and other non-beat markers. Use every time segment in `mitdb`.
- Compare locations in sample order. Match each detection to the first
  unmatched eligible reference within **±150 ms** (54 samples, inclusive).
  Consume both. If they cannot match, advance past the earlier one.
  These pairs maximize the count, without minimizing timing error.
  This uses the default tolerance from [PhysioNet's bxb](https://physionet.org/physiotools/wag/bxb-1.htm).
  It is a custom location-only comparison and makes no standards compliance claim.

## Reading the output

A matched pair is a true positive (TP). An extra detection is a false positive
(FP). A missed reference beat is a false negative (FN).

| Metric | Calculation |
| --- | --- |
| Sensitivity | TP / (TP + FN) |
| Precision | TP / (TP + FP) |
| F1 | 2 TP / (2 TP + FP + FN) |
| Median and 95th percentile absolute error | Time separation of matched pairs, in milliseconds |

Group scores pool beat counts and matched timing errors across the selected
records. Scores range from 0 to 1 in the CSV. Blank fields indicate undefined
metrics. The benchmark measures beat localization only.

## Data credit

Moody GB, Mark RG. [MIT-BIH Arrhythmia Database, version 1.0.0](https://doi.org/10.13026/C2F305).
PhysioNet, 2005.

Moody GB, Muldrow WE, Mark RG. A noise stress test for arrhythmia detectors.
Computers in Cardiology. 1984, 11, 381–384.
[MIT-BIH Noise Stress Test Database, version 1.0.0](https://doi.org/10.13026/C2HS3T).

Both datasets use the [Open Data Commons Attribution License v1.0](https://opendatacommons.org/licenses/by/1-0/).
[PhysioNet platform citation](https://doi.org/10.1038/s44360-026-00096-z).
Recordings and reference annotations are downloaded separately.
