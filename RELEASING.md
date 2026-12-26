# Releasing ECG Analyzer

The CLI and build metadata both use `__version__` in
`ecg_analyzer/__init__.py`. Use a new version for every published release.
Update the release links in `README.md` and the version, date and URL in
`CITATION.cff` in the same change.

## Build and check the files

From a clean checkout on macOS or Linux, use a fresh Python 3.13 environment.
Run the offline tests and check that CI on the release commit is green.

```sh
python -m pip install ".[wfdb]" build twine ruff
python -m unittest discover -v
ruff check .
ruff format --check .
version=$(python -c 'from ecg_analyzer import __version__; print(__version__)')
target=$(git rev-parse HEAD)
test -z "$(git status --porcelain)" || exit 1
work=$(mktemp -d)
mkdir "$work/source"
git archive "$target" | tar -x -C "$work/source"
python -m build --outdir "$work/dist" "$work/source"
python -m twine check --strict "$work"/dist/*
(
  cd "$work/dist" || exit 1
  shasum -a 256 "ecg_analyzer-$version-py3-none-any.whl" "ecg_analyzer-$version.tar.gz" > SHA256SUMS.txt
)
```

Inspect the wheel and source archive for unexpected files. Test each
distribution in its own clean virtual environment outside the checkout.
Run `ecg-analyzer --version`, then `ecg-analyzer demo --json`. The demo
should report 25 beats and 24 intervals.

## Publish on GitHub

Write release notes in `$work/notes.md`. Include the tested Python versions,
behavior changes and any known limitations. The release should contain both
distributions and the checksum file, in addition to GitHub's source archives.

```sh
git tag -a "v$version" "$target" -m "ECG Analyzer $version"
git push origin "refs/tags/v$version"
gh release create "v$version" --verify-tag --title "ECG Analyzer $version" \
  --notes-file "$work/notes.md" "$work"/dist/*
```

Test the installation command in the release notes from an empty directory.

## Publish the same files to PyPI

The [manual workflow](https://github.com/ajmeier2/ecg-analyzer/actions/workflows/publish-pypi.yml)
only runs from `main` in the upstream repository. Choose **Run workflow**,
enter the GitHub release tag and leave **Upload to PyPI** unchecked for a
verification run. It checks the release files against `SHA256SUMS.txt` and
runs Twine's metadata checks. Inspect the results before uploading.

For the first upload, sign in to the intended owner's
[PyPI publishing settings](https://pypi.org/manage/account/publishing/) and
add a GitHub [pending publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/).

| Field | Value |
| --- | --- |
| PyPI project | `ecg-analyzer` |
| Owner | `ajmeier2` |
| Repository | `ecg-analyzer` |
| Workflow | `publish-pypi.yml` |
| Environment | `pypi` |

Registration alone does not reserve the package name. Check that the name
is still available or that the project is already yours. The workflow uses
short-lived credentials. Keep passwords and API tokens out of the repository.

To upload, run the workflow again for the same tag with **Upload to PyPI**
checked. Confirm the file hashes on PyPI, then test a version-pinned install
from the public index in a fresh environment. PyPI filenames cannot be reused.
