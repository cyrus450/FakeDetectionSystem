"""Select bounded row groups from ComplexDataLab/OpenFake (CC BY-NC 4.0)."""

import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq
import requests
from PIL import Image, ImageOps
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

REVISION = "d55c35d7425ae688a161c5026000352e0e91d331"
ROOT = Path("datasets/openfake-research")


class Remote(io.RawIOBase):
    def __init__(self, name, size):
        self.url = f"https://huggingface.co/datasets/ComplexDataLab/OpenFake/resolve/{REVISION}/" + name
        self.size = size
        self.pos = 0
        self.session = requests.Session()
        self.session.mount(
            "https://",
            HTTPAdapter(
                max_retries=Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
            ),
        )

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = [0, self.pos, self.size][whence] + offset
        return self.pos

    def read(self, size=-1):
        end = min(self.size, self.pos + size)
        if not 0 < size < 165000000:
            raise ValueError("Range exceeds limit")
        result = bytearray()
        while self.pos < end:
            a = self.pos
            stop = min(a + 16000000, end)
            with self.session.get(
                self.url + f"?start={a}&stop={stop}",
                headers={"Range": f"bytes={a}-{stop - 1}"},
                stream=True,
                timeout=75,
            ) as r:
                r.raise_for_status()
                if not r.headers["Content-Range"].startswith(f"bytes {a}-{stop - 1}/"):
                    raise ValueError("Wrong range")
                part = r.raw.read(stop - a)
                if len(part) != stop - a:
                    raise ValueError("Incomplete range")
                result.extend(part)
                self.pos = stop
        return bytes(result)


def sample(job):
    split, index, item = job
    path = ROOT / f"{split}-{index}.jsonl"
    if path.exists() and all(
        Path(json.loads(line)["path"]).exists() for line in path.read_text().splitlines()
    ):
        return
    parquet = pq.ParquetFile(Remote(item["rfilename"], item["size"]))
    rows = parquet.read_row_group(
        index, columns=["image", "model", "label", "image_sha256", "row_id"], use_threads=False
    ).to_pylist()
    out = []
    for row in rows:
        raw = row.pop("image")["bytes"]
        digest = hashlib.sha256(raw).hexdigest()
        if digest != row["image_sha256"] or row["label"] not in ("real", "fake"):
            raise ValueError("Invalid benchmark row")
        with Image.open(io.BytesIO(raw)) as src:
            if src.width * src.height > 25000000:
                continue
            rgb = ImageOps.exif_transpose(src).convert("RGB")
            rgb.thumbnail((768, 768), Image.Resampling.LANCZOS)
            rgb.info.clear()
            target = ROOT / (digest + ".png")
            rgb.save(target, compress_level=1)
            row.update(path=str(target), pixels=hashlib.sha256(rgb.tobytes()).hexdigest(), split=split)
            out.append(row)
    path.write_text("".join(json.dumps(r) + "\n" for r in out))
    print(path, len(out), flush=True)


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True)
    data = requests.get(
        f"https://huggingface.co/api/datasets/ComplexDataLab/OpenFake/revision/{REVISION}?blobs=true",
        timeout=30,
    ).json()
    jobs = []
    for split, n in [("train", 3), ("validation", 4), ("test", 2)]:
        f = next(x for x in data["siblings"] if x["rfilename"].startswith("core/" + split + "-00000"))
        jobs.extend((split, i, f) for i in range(n))
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(sample, jobs))
