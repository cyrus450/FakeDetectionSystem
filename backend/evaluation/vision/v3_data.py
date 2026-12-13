"""Bounded public development and holdout selection. No user files."""

import hashlib
import io
import json
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq
import requests
from PIL import Image

from ..manifest import write_manifest
from ..sample_image_holdout import portraits
from .sample import REVISION, Remote

ROOT = Path("datasets/vision-v3")
PHONE_REV = "d1c9af91dc1c2a1c0861c562073f3e2da7da39fe"
PHONE_HASH = "ef1fe3e77e21d44c4cb29f4b44ad69bc3b83bfd3038531605c5ee315a2cb0201"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def save(name, rows):
    target = ROOT / (name + ".jsonl")
    target.with_suffix(".partial").write_text("".join(json.dumps(r) + "\n" for r in rows))
    target.with_suffix(".partial").replace(target)
    print(name, len(rows), flush=True)


def phones():
    p = ROOT / "phones.zip"
    if not p.exists():
        with (
            requests.get(
                f"https://huggingface.co/datasets/chandrabhuma/SCIMD-17/resolve/{PHONE_REV}/SCIMD-17.zip",
                stream=True,
                timeout=90,
            ) as r,
            p.with_suffix(".part").open("wb") as f,
        ):
            r.raise_for_status()
            for chunk in r.iter_content(1024 * 1024):
                if f.tell() + len(chunk) > 174438734:
                    raise ValueError("Size mismatch")
                f.write(chunk)
        p.with_suffix(".part").replace(p)
    with p.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != PHONE_HASH:
            raise ValueError("SCIMD digest mismatch")
    rows = []
    with zipfile.ZipFile(p) as z:
        models = defaultdict(list)
        for k in z.namelist():
            if k.lower().endswith((".jpg", ".jpeg")) and not any(
                t in k.lower() for t in ("chatgpt", "screenshot", "whatsapp", "generated", "gemini")
            ):
                models[k.split("/")[-2]].append(k)
        for i, device in enumerate(sorted(models)):
            part = (
                "phone_test"
                if device in ("SamsungM13_5G", "VIVO_V50_5G", "Motog85_5G", "Nothing_A001")
                else "phone_val"
                if device in ("Realme_6i", "Xiaomi_M2101K6P")
                else "phone_train"
            )
            for key in sorted(models[device], key=lambda k: sha(k.encode()))[
                : 32 if part.endswith("test") else 20
            ]:
                rows.append(dict(member=key, split=part, label=0, generator=device))
    save("phones", rows)


def group(job):
    split, idx, item = job
    tag = f"of-{split}-{idx}"
    if (ROOT / (tag + ".jsonl")).exists():
        return
    parquet = pq.ParquetFile(Remote(item["rfilename"], item["size"]))
    rows = parquet.read_row_group(
        0, columns=["image", "model", "label", "image_sha256"], use_threads=False
    ).to_pylist()
    out = []
    for r in rows:
        raw = r["image"]["bytes"]
        key = sha(raw)
        if key != r["image_sha256"] or r["label"] not in ("fake", "real"):
            raise ValueError("Invalid OpenFake example")
        with Image.open(io.BytesIO(raw)) as im:
            if im.width * im.height > 16000000:
                continue
        path = ROOT / key
        path.write_bytes(raw)
        out.append(
            dict(split="of_" + split, label=int(r["label"] == "fake"), generator=r["model"], path=str(path))
        )
    save(tag, out)


def faces():
    target = ROOT / "faces.jsonl"
    if target.exists():
        return
    with requests.Session() as session:
        samples = list(portraits(session, starts=(750, 2090, 4640, 5550, 6190, 7920), directory=ROOT))
        if len(samples) != 288:
            raise ValueError("Insufficient face pairs")
        write_manifest(samples, target)


def main():
    ROOT.mkdir(exist_ok=True)
    phones()
    items = requests.get(
        f"https://huggingface.co/api/datasets/ComplexDataLab/OpenFake/revision/{REVISION}?blobs=true",
        timeout=30,
    ).json()["siblings"]
    jobs = []
    for split, indices in [
        ("train", (2, 8, 19)),
        ("validation", (2,)),
        ("test", (4, 9)),
        ("audit", (3, 7)),
    ]:
        partition = "test" if split == "audit" else split
        files = [i for i in items if i["rfilename"].startswith("core/" + partition + "-")]
        jobs.extend((split, i, files[i]) for i in indices)
    with ThreadPoolExecutor(3) as pool:
        future = pool.submit(faces)
        list(pool.map(group, jobs))
        future.result()


if __name__ == "__main__":
    main()
