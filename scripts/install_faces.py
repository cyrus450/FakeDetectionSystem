"""Install just the two InsightFace buffalo_l files used by the image pipeline."""

import hashlib
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import requests

URL = "https://github.com/deepinsight/insightface/releases/download/model-zoo/buffalo_l.zip"
DIRECTORY = Path.home() / ".insightface" / "models" / "buffalo_l"
DIGESTS = {
    "det_10g.onnx": "5838f7fe053675b1c7a08b633df49e7af5495cee0493c7dcf6697200b85b5b91",
    "2d106det.onnx": "f001b856447c413801ef5c42091ed0cd516fcd21f2d6b79635b1e733a7109dbf",
}


def verify(folder=DIRECTORY):
    for name, expected in DIGESTS.items():
        with (folder / name).open("rb") as model:
            if hashlib.file_digest(model, "sha256").hexdigest() != expected:
                raise ValueError(
                    f"Hash mismatch for {name}. Back up the existing file before reinstalling."
                )


def download(archive):
    # The two verified members are within the first 22 MiB of the known
    # buffalo_l layout. ZipFile also needs the central directory at the end.
    # A sparse file avoids fetching unrelated recognition weights.
    total = 288_621_354
    ranges = [(0, 22 * 1024**2 - 1), (total - 65536, total - 1)]
    with archive.open("wb") as out:
        for start, end in ranges:
            with requests.get(
                URL, headers={"Range": f"bytes={start}-{end}"}, timeout=120, stream=True
            ) as response:
                response.raise_for_status()
                if response.status_code == 200:  # Full response if the server ignores Range.
                    start, end = 0, total - 1
                elif response.headers.get("Content-Range") != f"bytes {start}-{end}/{total}":
                    raise ValueError("Unexpected buffalo_l archive layout")
                out.seek(start)
                for block in response.iter_content(1024 * 1024):
                    if out.tell() + len(block) > end + 1:
                        raise ValueError("Unexpected download size")
                    out.write(block)
                if out.tell() != end + 1:
                    raise ValueError("Incomplete buffalo_l download")
                if response.status_code == 200:
                    break


def install():
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    if all((DIRECTORY / name).is_file() for name in DIGESTS):
        verify()
        return
    with TemporaryDirectory(dir=DIRECTORY) as tmp:
        work = Path(tmp)
        archive = work / "buffalo_l.zip"
        download(archive)
        with ZipFile(archive) as package:
            for name in DIGESTS:
                (entry,) = [i for i in package.infolist() if Path(i.filename).name == name]
                if entry.file_size > 25_000_000:
                    raise ValueError(f"Unexpected size for {name}")
                with package.open(entry) as src, (work / name).open("wb") as dst:
                    shutil.copyfileobj(src, dst)
        verify(work)
        for name in DIGESTS:
            if not (DIRECTORY / name).exists():
                (work / name).replace(DIRECTORY / name)
    verify()


if __name__ == "__main__":
    install()
    print("Verified buffalo_l detector and 106-point landmarks.")
