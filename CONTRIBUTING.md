# Contributing to ECG Analyzer

A useful first contribution is a small, reproducible case where the analyzer
misses a beat, accepts malformed input or produces a confusing message. Fixes
to the examples and documentation are welcome too.

## Report a problem

[Open an issue](https://github.com/ajmeier2/ecg-analyzer/issues/new/choose)
with the command, expected result, actual result and versions. Run
`ecg-analyzer --version` and `python --version` to check.

**Keep recordings and identifying information out of GitHub.** Use
`ecg-analyzer demo --save-signal example.csv` to make a synthetic input, or
name a public PhysioNet database, version, record, channel and time range.
Replace local paths and usernames in pasted output. Please keep questions
about individual health or diagnosis out of the issue tracker.

## Run the code locally

Use Python 3.9 or newer in a fresh virtual environment. From your checkout, run

```sh
python -m pip install --upgrade pip
python -m pip install -e ".[wfdb]"
python -m pip install ruff
python -m unittest discover -v
ruff check .
ruff format --check .
ecg-analyzer demo --json
```

The tests use generated signals and temporary files. After installation, the
test suite works offline. For a smaller installation, use `python -m pip install -e .`
and expect tests that require WFDB to skip.

## Submit a change

1. Fork the repository and make a branch for one change.
2. Add a small offline regression test for any behavior change. Include the
   old and new output when a command's behavior changes.
3. For changes to detection, follow the [benchmark protocol](benchmarks/README.md).
   Describe the data used for tuning, show gains and regressions by record, and
   keep reference annotations separate from detection. Once a recording has
   informed a change, label it as development data for that change.
4. Run the checks above and inspect `git diff --cached` before committing. Keep
   recordings, annotations and generated analysis files local.
5. Open a pull request with your reasoning and the checks you ran. Flag any
   checks you couldn't run.

The project focuses on offline beat location and raw RR intervals. The code
is available under the [MIT license](LICENSE). Public datasets have separate
licenses and attribution requirements.
