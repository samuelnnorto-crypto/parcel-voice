"""Download public assets only on explicit request. Verify every file before use."""

import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
MANIFEST = json.loads((BASE / "assets.json").read_text(encoding="utf8"))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verified(path, info):
    return (
        path.is_file() and path.stat().st_size == info["size"] and digest(path) == info["sha256"]
    )


def obtain(root, online=False):
    root = root.resolve()
    root.mkdir(exist_ok=True, parents=True)
    for entry in MANIFEST:
        path = (root / entry["path"]).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Invalid asset path")
        if verified(path, entry):
            continue
        if path.exists():
            raise RuntimeError(
                f"Size or checksum differs for {path.name}. Check that file before continuing."
            )
        if not online:
            raise FileNotFoundError(
                f"{path.name} is missing. Run prepare.py --download for a new installation."
            )
        url = entry["url"]
        if not url.startswith(("https://huggingface.co/", "https://github.com/")):
            raise ValueError("Unexpected source")
        print("Downloading", path.name, flush=True)
        path.parent.mkdir(exist_ok=True, parents=True)
        part = path.with_suffix(path.suffix + ".part")
        n = part.stat().st_size if part.exists() else 0
        if n >= entry["size"]:
            n = 0
        request = Request(url, headers={"Range": f"bytes={n}-"} if n else {})
        with urlopen(request, timeout=130) as resp:
            if not resp.geturl().startswith("https://"):
                raise RuntimeError("HTTPS required")
            if resp.status != 206:
                n = 0
            with part.open("ab" if n else "wb") as f:
                shutil.copyfileobj(resp, f, 1024 * 256)
        if not verified(part, entry):
            raise RuntimeError(f"Checksum mismatch for {path.name}. Download did not complete.")
        part.replace(path)
    runtime = root / "llama"
    with zipfile.ZipFile(root / "llama.zip") as z:
        for item in z.infolist():
            dest = (runtime / item.filename).resolve()
            if not dest.is_relative_to(runtime.resolve()):
                raise ValueError("Unexpected archive path")
            if item.is_dir():
                continue
            if dest.exists():
                with z.open(item) as f:
                    expected = hashlib.file_digest(f, "sha256").hexdigest()
                if digest(dest) != expected:
                    raise ValueError(f"Runtime differs from archive for {item.filename}")
            else:
                z.extract(item, runtime)
    if not (runtime / "llama-server.exe").is_file():
        raise FileNotFoundError("llama-server.exe")
    return root


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", default=BASE / "assets", type=Path)
    parser.add_argument(
        "--download", action="store_true", help="Allow 1.34 GB of public asset downloads"
    )
    args = parser.parse_args()
    obtain(args.assets, args.download)
    print("Verified the local weights and CPU runtime.")
