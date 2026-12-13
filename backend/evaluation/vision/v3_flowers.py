"""Independent stress test on the iPhone side of the CycleGAN flower benchmark."""

import io
import json

import pyarrow.parquet as pq
import requests
from PIL import Image

from .extract import score
from .v3_data import ROOT, sha


def main():
    out = ROOT / "flowers.jsonl"
    p = ROOT / "flower.parquet"
    if not p.exists():
        r = requests.get(
            "https://huggingface.co/datasets/huggan/iphone2dslr_flower/resolve/c4f40db4563d2acebd3a92c9b968f00c95234472/data/test-00000-of-00001.parquet",
            timeout=90,
        )
        r.raise_for_status()
        p.write_bytes(r.content)
    if sha(p.read_bytes()) != "73dcb0937c5468291baa968bb29ace6cb5453cc98b3372141018614d0aa56afc":
        raise ValueError("Flower dataset checksum mismatch")
    items = next(pq.ParquetFile(p).iter_batches(batch_size=120, columns=["imageA"])).to_pylist()
    seen = set()
    with out.with_suffix(".pending").open("w") as f:
        for i in range(0, len(items), 6):
            batch = []
            for item in items[i : i + 6]:
                im = Image.open(io.BytesIO(item["imageA"]["bytes"])).convert("RGB")
                key = sha(im.tobytes())
                if key in seen:
                    continue
                seen.add(key)
                batch.append(
                    (dict(split="flower", key=key, group=key, generator="CycleGAN flower A", label=0), im)
                )
            if batch:
                for row in score(batch):
                    f.write(json.dumps(row, allow_nan=False) + "\n")
    out.with_suffix(".pending").replace(out)
    print(len(seen), "flower images")


if __name__ == "__main__":
    main()
