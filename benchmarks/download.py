"""Download only the signal, header and beat labels for each MIT-BIH record."""

import hashlib
import re
from pathlib import Path
from time import sleep
from urllib.error import URLError
from urllib.request import Request, urlopen

DATABASES = {
    "mitdb": r"[0-9]{3}",
    "nstdb": r"11[89]e(?:24|18|12|06|00|_6)",
}


def fetch(database: str, filename: str) -> bytes:
    request = Request(
        f"https://physionet.org/files/{database}/1.0.0/{filename}",
        headers={"User-Agent": "ecg-analyzer/0.1 MIT-BIH benchmark"},
    )
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as response:
                return response.read()
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
            sleep(2**attempt)


def download(directory: Path, records: list[str], *, database: str = "mitdb") -> None:
    """Verify existing files too. Never silently overwrite a different local file."""
    if database not in DATABASES:
        raise ValueError(f"Unsupported database: {database}")
    for record in records:
        if not re.fullmatch(DATABASES[database], record):
            raise ValueError(f"Invalid {database} record: {record}")
    directory.mkdir(parents=True, exist_ok=True)
    manifest = fetch(database, "SHA256SUMS.txt").decode("ascii").splitlines()
    hashes = {name: digest for digest, name in (line.split() for line in manifest)}
    for record in records:
        for suffix in (".hea", ".dat", ".atr"):
            name = record + suffix
            path = directory / name
            if name not in hashes:
                raise ValueError(f"Record {record} missing from the PhysioNet manifest")
            existing = path.exists()
            data = path.read_bytes() if existing else fetch(database, name)
            if hashlib.sha256(data).hexdigest() != hashes[name]:
                raise ValueError(f"Checksum mismatch for {path}. Inspect the file and retry.")
            if not existing:
                with path.open("xb") as output:
                    output.write(data)
        print(f"Verified {record}", flush=True)
