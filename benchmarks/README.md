# MIT-BIH beat detection benchmark

Run from the repository root. A single record takes about 2 MB. All 48 take
about 94 MB. The downloader checks each header, signal and annotation file
against PhysioNet's SHA-256 manifest, including files it reuses.

```sh
python -m pip install -e ".[wfdb]"
python -m benchmarks.mitdb --download --records 100
python -m benchmarks.mitdb --download --csv my-results.csv
```

If the files are already on disk, omit `--download` for offline use. The
default folder is `data/mitdb`. Use `--data PATH` to point to another
directory with the same filename layout. Choose a new output filename each time.

## Protocol

- Use [MIT-BIH Arrhythmia Database 1.0.0](https://physionet.org/content/mitdb/1.0.0/).
  Each record is analyzed independently from beginning to end, including
  the first five minutes. Use the first channel at 360 Hz, even if another
  channel has cleaner beats. Include all 48 records, including paced recordings.
- Development used the 23 records numbered 100–124. The 25 records
  numbered 200–234 were reserved for evaluation after fixing the detector.
  These groups come from the same database and are not an external validation.
  See [the record list](mitdb.py) for the exact split.
- Detect peaks from the signal before loading the `.atr` reference.
  Keep the [WFDB beat codes](https://physionet.org/physiotools/wpg/wpg_36.htm),
  including unclassifiable beats. Ignore rhythm changes, noise flags, flutter
  waves and other non-beat markers. No time segments are removed.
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
metrics. This measures beat localization, not rhythm classification, variability
accuracy or clinical safety.

## Data credit

Moody GB, Mark RG. [MIT-BIH Arrhythmia Database, version 1.0.0](https://doi.org/10.13026/C2F305).
PhysioNet, 2005. Data licensed under the [Open Data Commons Attribution License v1.0](https://opendatacommons.org/licenses/by/1-0/).
[PhysioNet platform citation](https://doi.org/10.1038/s44360-026-00096-z).
Recordings and reference annotations are downloaded separately.
