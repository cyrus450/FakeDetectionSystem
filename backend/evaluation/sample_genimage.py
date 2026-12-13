"""Stream bounded Arrow batches from a pinned GenImage release for a small pilot."""

import argparse
import hashlib
import io
import random
import struct
from collections import Counter
from pathlib import Path

import pyarrow as pa
import requests
from PIL import Image

from .manifest import build_record, write_manifest

DATASET = "nebula/GenImage-arrow"
REVISION = "3f4b9f921a673be09a93b335ed728cea0c6ecf33"
FAMILIES = ("ADM", "BigGAN", "stable_diffusion_v_1_5", "glide")
BYTE_LIMIT = 32 * 1024 * 1024


def read_range(path, start, end):
    url = f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/{path}?range_start={start}"
    with requests.get(url, headers={"Range": f"bytes={start}-{end}"}, stream=True, timeout=45) as response:
        response.raise_for_status()
        if not response.headers.get("Content-Range", "").startswith(f"bytes {start}-"):
            raise ValueError("Dataset host did not honor the bounded range")
        return response.raw.read(end - start + 1)


def batch_rows(shard, tail):
    path, size = shard["path"], shard["size"]
    head = read_range(path, 0, 8191)
    reader = pa.BufferReader(head)
    schema = pa.ipc.read_schema(reader)
    if not tail:
        block = read_range(path, reader.tell(), min(size - 1, reader.tell() + BYTE_LIMIT - 1))
        return pa.ipc.read_record_batch(pa.BufferReader(block), schema).to_pylist()
    # Arrow IPC streams have aligned continuation markers. Decode a complete
    # batch near the end without pulling the intervening hundreds of MB.
    start = max(0, size - BYTE_LIMIT)
    block = read_range(path, start, size - 1)
    pos = len(block)
    while (pos := block.rfind(b"\xff" * 4, 0, pos)) >= 0:
        if (start + pos) % 8 or pos + 8 >= len(block):
            continue
        length = struct.unpack_from("<i", block, pos + 4)[0]
        if length <= 0 or length > 4096:
            continue
        try:
            return pa.ipc.read_record_batch(pa.BufferReader(memoryview(block)[pos:]), schema).to_pylist()
        except (pa.ArrowInvalid, OSError):
            continue
    raise ValueError(f"No complete Arrow record batch in tail of {path}")


def sample(output, per_class):
    output.mkdir(parents=True, exist_ok=True)
    records, seen_pixels, seen_names = [], set(), set()
    for family in FAMILIES:
        root = f"data/test/{family}"
        index = requests.get(
            f"https://huggingface.co/api/datasets/{DATASET}/tree/{REVISION}/{root}",
            timeout=30,
        )
        index.raise_for_status()
        shards = [row for row in index.json() if row["path"].endswith(".arrow")]
        # The first and last shards cover the two classes on ordered releases.
        counts = Counter()
        for entry, tail in [(shards[0], False), (shards[-1], True), (shards[-1], False), (shards[0], True)]:
            shard = entry["path"]
            rows = batch_rows(entry, tail)
            random.Random(f"42/{shard}").shuffle(rows)
            for row in rows:
                label = {0: "real", 1: "fake"}[row["label"]]
                if counts[label] >= per_class:
                    continue
                source_path = row["image_path"]
                key = (label, Path(source_path).name) if label == "real" else (family, source_path)
                with Image.open(io.BytesIO(row["image"])) as im:
                    rgb = im.convert("RGB")
                    digest = hashlib.sha256(f"{rgb.size}:".encode() + rgb.tobytes()).hexdigest()
                    extension = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}[im.format]
                if digest in seen_pixels or key in seen_names:
                    continue
                seen_pixels.add(digest)
                seen_names.add(key)
                path = output / (digest + extension)
                path.write_bytes(row["image"])
                records.append(build_record(path, modality="image", label=label, source=DATASET,
                    group_id=digest, generator_family=family, metadata={"revision": REVISION,
                    "source_path": source_path, "shard": shard, "source_label": row["label"],
                    "category": "photograph" if label == "real" else "generated"}))
                counts[label] += 1
            if counts["real"] == counts["fake"] == per_class:
                break
        if counts["real"] != per_class or counts["fake"] != per_class:
            raise ValueError(f"Insufficient distinct samples in {family}: {counts}")
        print(f"{family} {dict(counts)}", flush=True)
    write_manifest(records, output / "manifest.jsonl")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("datasets/genimage-pilot"))
    parser.add_argument("--per-class", type=int, choices=range(1, 33), default=12, metavar="1..32")
    args = parser.parse_args()
    sample(args.output, args.per_class)
