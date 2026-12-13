"""LICAM iPhone 15 Pro low-light controls. Follow the published scene splits."""

import hashlib
import io
import json
import zipfile
from pathlib import PurePosixPath

import requests
from PIL import Image

from .v3_data import ROOT, sha


def images():
    # Stream the public archive. Never extract member paths or keep raw photos.
    address = requests.get(
        "https://raw.githubusercontent.com/diegovalsesia/licam-dataset/main/images/download_link.txt",
        timeout=25,
    )
    address.raise_for_status()
    url = address.text.strip().replace("dl=0", "dl=1")
    if not url.startswith("https://www.dropbox.com/scl/fo/"):
        raise ValueError("Unknown archive host")
    archive = ROOT / "licam.zip"
    if not archive.exists():
        with (
            requests.get(url, stream=True, timeout=120) as response,
            archive.with_suffix(".part").open("wb") as f,
        ):
            response.raise_for_status()
            if int(response.headers.get("content-length", 0)) > 1850000000:
                raise ValueError("Unexpected archive size")
            for chunk in response.iter_content(1048576):
                f.write(chunk)
                if f.tell() > 1850000000:
                    raise ValueError("Unexpected archive size")
        archive.with_suffix(".part").replace(archive)
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            if "/sharp/" not in member.filename or member.is_dir():
                continue
            if member.file_size > 20_000_000:
                raise ValueError("Unexpected image size")
            yield PurePosixPath(member.filename), z.read(member)


def main():
    from .extract import score

    target = ROOT / "cameras.jsonl"
    pending = target.with_suffix(".pending")
    seen = set()
    batch = []
    with pending.open("w") as f:

        def flush():
            for r in score(batch):
                f.write(json.dumps(r, allow_nan=False) + "\n")
            batch.clear()
            f.flush()
            print(len(seen), flush=True)

        for name, data in images():
            if not seen:
                print(name, flush=True)
            if "sharp" not in str(name).lower():
                continue
            with Image.open(io.BytesIO(data)) as src:
                im = src.convert("RGB")
            key = sha(im.tobytes())
            if key in seen:
                continue
            seen.add(key)
            part = name.parts[0]
            if part not in ("train", "val", "test"):
                raise ValueError("Unknown partition")
            group = part
            row = dict(
                split="camera_" + part, key=key, label=0, generator="LICAM iPhone 15 Pro", group=group
            )
            batch.append((row, im))
            if len(batch) == 6:
                flush()
        if batch:
            flush()
    if len(seen) < 380:
        raise ValueError("Incomplete camera set")
    digest = hashlib.sha256(
        "".join(json.loads(x)["key"] for x in pending.read_text().splitlines()).encode()
    ).hexdigest()
    if digest != "71339d9f42e419df58a857a1d271322aaefcb38ef1e49e3999d2bfed99630af7":
        raise ValueError("LICAM pixels changed")
    pending.replace(target)


if __name__ == "__main__":
    main()
