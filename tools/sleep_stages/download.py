"""Download sleep-accel 1.0.0; raw data never enter the repository.

Run: uv run python -m tools.sleep_stages.download
Only this offline development command accesses the network.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

ROOT = Path.home() / ".cache/pulso/datasets/sleep-accel-1.0.0"
BASE = "https://physionet.org/files/sleep-accel/1.0.0/"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download(root: Path = ROOT) -> None:
    root.mkdir(parents=True, exist_ok=True)
    with urlopen(BASE + "SHA256SUMS.txt", timeout=120) as response:
        manifest = response.read()
    entries: dict[str, str] = {}
    for line in manifest.decode().splitlines():
        digest, name = line.split(maxsplit=1)
        name = name.lstrip("*")
        if name == "LICENSE.txt" or name.startswith(("motion/", "heart_rate/", "labels/")):
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("Unsafe manifest path")
            entries[name] = digest

    def fetch(item: tuple[str, str]) -> None:
        name, digest = item
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and sha256(target) == digest:
            return
        temp = target.with_suffix(".partial")
        with urlopen(BASE + name, timeout=300) as response, temp.open("wb") as stream:
            shutil.copyfileobj(response, stream)
        if sha256(temp) != digest:
            raise ValueError(f"SHA256 mismatch: {name}")
        temp.replace(target)
        print(f"verified {name}", flush=True)

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(fetch, entries.items()))
    (root / "SHA256SUMS.txt").write_bytes(manifest)
    (root / "verified.json").write_text(json.dumps(entries, sort_keys=True, indent=2) + "\n")
    print(f"Verified {len(entries)} files in {root}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    download(parser.parse_args().root)
