"""Extract V3 research scores in small batches. Resume from the feature cache."""

import io
import json
import zipfile
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps

from .extract import CACHE, score
from .v3_data import ROOT, sha

OUT = ROOT / "features.jsonl"


def examples():
    with zipfile.ZipFile(ROOT / "phones.zip") as phones:
        for path in [ROOT / "phones.jsonl", *sorted(ROOT.glob("of-*.jsonl")), ROOT / "faces.jsonl"]:
            if not path.exists():
                continue
            for n, r in enumerate(map(json.loads, path.read_text().splitlines())):
                if path.name == "faces.jsonl":
                    yield (
                        {
                            "split": "face_test"
                            if n % 96 >= 64
                            else "face_train"
                            if n % 96 < 48
                            else "face_val",
                            "generator": r["metadata"]["category"],
                            "label": int(r["label"] == "fake"),
                            "group": r["group_id"],
                        },
                        Path(r["path"]).read_bytes(),
                    )
                elif "member" in r:
                    yield r, phones.read(r["member"])
                else:
                    raw = Path(r["path"]).read_bytes()
                    if sha(raw) != Path(r["path"]).name:
                        raise ValueError("OpenFake image changed")
                    yield r, raw


def records():
    old = list(map(json.loads, CACHE.read_text().splitlines()))
    seen = {r["key"] for r in old}
    existing = set()
    for file in [
        *Path("datasets/image-holdout").glob("portraits.jsonl"),
        *Path("datasets/image-specialists").glob("faces.jsonl"),
        Path("datasets/image-release/portrait.jsonl"),
    ]:
        existing.update(json.loads(line)["group_id"] for line in file.read_text().splitlines())
    for row, raw in examples():
        if row.get("group") in existing:
            raise ValueError("SegDeep identity reused")
        with Image.open(io.BytesIO(raw)) as src:
            im = ImageOps.exif_transpose(src).convert("RGB")
        # Match serving and keep native detail. Bound extraction memory on very large public files.
        im.thumbnail((1792, 1792), Image.Resampling.LANCZOS)
        data = im.tobytes()
        key = sha(data)
        alt = sha(f"{im.size}:".encode() + data)
        small = im.copy()
        small.thumbnail((768, 768), Image.Resampling.LANCZOS)
        marker = sha(small.tobytes())
        if seen.intersection((key, alt, marker)):
            continue
        seen.update((key, alt, marker))
        info = dict(
            key=key,
            label=row["label"],
            split=row["split"],
            generator=row["generator"],
            group=row.get("group", key),
        )
        yield info, im
        if row["split"] == "of_test":
            buf = io.BytesIO()
            im.resize((384, 384), Image.Resampling.BICUBIC).save(buf, format="JPEG", quality=80)
            yield {**info, "split": "of_jpeg"}, Image.open(buf).convert("RGB")


def main():
    done = set()
    if OUT.exists():
        done = {(r["split"], r["key"]) for r in map(json.loads, OUT.read_text().splitlines())}
    batch = []
    with OUT.open("a") as f:

        def flush():
            for r in score(batch):
                f.write(json.dumps(r, allow_nan=False) + "\n")
            f.flush()
            print(batch[-1][0]["split"], f.tell(), flush=True)
            batch.clear()

        for row, im in records():
            if (row["split"], row["key"]) in done:
                continue
            batch.append((row, im))
            if len(batch) >= 6:
                flush()
        if batch:
            flush()
    print(Counter(r["split"] for r in map(json.loads, OUT.read_text().splitlines())))


if __name__ == "__main__":
    main()
