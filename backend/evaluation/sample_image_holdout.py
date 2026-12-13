"""Bounded, test-only GenImage and SegDeep sampling. Never extract whole archives."""

import hashlib
import io
from pathlib import Path
import random
import zipfile

import pyarrow as pa
from PIL import Image
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .image_pilot_variants import pilot_partitions
from .manifest import build_record, load_manifest, write_manifest
from .sample_genimage import DATASET, REVISION

ROOT = Path("datasets/image-holdout")
PILOT = Path("datasets/genimage-pilot/manifest.jsonl")
GENERATORS = ("VQDM", "Midjourney", "wukong")
FACE_SOURCE = "doi:10.5281/zenodo.22086398"
FACE_ARCHIVES = {"real": 3840210677, "swap": 3627840213, "fake": 4067582125}
MIB = 1024 * 1024


class RangeFile(io.RawIOBase):
    """Seekable, bounded HTTP reader for PyArrow and ZipFile."""
    def __init__(self, session, url, size, budget):
        self.session, self.url, self.size = session, url, size
        self.remaining = budget
        self.pos = self.start = 0
        self.block = b""

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        pos = (0, self.pos, self.size)[whence] + offset
        if pos < 0:
            raise ValueError("Negative file position")
        self.pos = pos
        return pos

    def read(self, size=-1):
        end = self.size if size < 0 else min(self.pos + size, self.size)
        if end - self.pos > 128 * MIB:
            raise ValueError("Oversized archive read")
        out = bytearray()
        while self.pos < end:
            if not self.start <= self.pos < self.start + len(self.block):
                start = self.pos
                stop = min(self.size, start + 8 * MIB)
                if stop - start > self.remaining:
                    raise ValueError("Transfer budget reached")
                headers = {"Range": f"bytes={start}-{stop-1}", "Accept-Encoding": "identity"}
                with self.session.get(self.url, headers=headers, stream=True, timeout=60) as response:
                    response.raise_for_status()
                    if response.status_code != 206 or response.headers.get("Content-Range") != f"bytes {start}-{stop-1}/{self.size}":
                        raise ValueError("Remote archive did not honor byte range")
                    self.block = response.raw.read(stop - start)
                if len(self.block) != stop - start:
                    raise EOFError("Truncated archive response")
                self.start = start
                self.remaining -= len(self.block)
            n = min(end, self.start + len(self.block)) - self.pos
            i = self.pos - self.start
            out.extend(self.block[i:i+n])
            self.pos += n
        return bytes(out)


def original_record(data, label, source, family, metadata, group=None, *, directory=ROOT):
    with Image.open(io.BytesIO(data)) as image:
        rgb = image.convert("RGB")
        pixels = hashlib.sha256(f"{rgb.size}:".encode() + rgb.tobytes()).hexdigest()
        extension = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}[image.format]
    path = directory / (hashlib.sha256(data).hexdigest() + extension)
    path.write_bytes(data)
    return build_record(path, modality="image", label=label, source=source, group_id=group or pixels,
                        generator_family=family, metadata={**metadata, "pixels": pixels})


def genimage(session, pilot, *, families=GENERATORS, per_class=64, directory=ROOT):
    # GenImage shares ImageNet originals across generators. Exclude both decoded
    # duplicates and source IDs from the previous pilot and earlier cohorts.
    seen = {r.group_id for r in pilot}
    names = {Path(r.metadata["source_path"]).name for r in pilot if r.label == "real"}
    for family in families:
        url = f"https://huggingface.co/api/datasets/{DATASET}/tree/{REVISION}/data/test/{family}"
        response = session.get(url, timeout=30)
        response.raise_for_status()
        shards = sorted((r for r in response.json() if r["path"].endswith(".arrow")), key=lambda r: r["path"])
        for code, label, shard in [(0, "real", shards[0]), (1, "fake", shards[-1])]:
            path = shard["path"]
            url = f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/{path}"
            stream = RangeFile(session, url, shard["size"], (48 if code == 0 else 128) * MIB)
            count = 0
            rng = random.Random(f"holdout/{family}/{code}")
            for batch in pa.ipc.open_stream(stream):
                order = list(range(len(batch)))
                rng.shuffle(order)
                for index in order:
                    row = batch.slice(index, 1).to_pylist()[0]
                    name = Path(row["image_path"]).name
                    if row["label"] != code or (not code and name in names):
                        continue
                    record = original_record(row["image"], label, DATASET, family, {
                        "revision": REVISION, "shard": path, "source_path": row["image_path"],
                        "category": "generated" if code else "photograph", "source_label": code},
                        directory=directory)
                    if record.group_id in seen:
                        continue
                    seen.add(record.group_id)
                    if not code:
                        names.add(name)
                    count += 1
                    yield record
                    if count == per_class:
                        break
                if count == per_class:
                    break
            if count != per_class:
                raise ValueError(f"Insufficient distinct {family} {label} images")
            print(f"{family} {label}: {count}", flush=True)


def portraits(session, *, starts=(625, 4130, 7810), directory=ROOT):
    # Three spaced blocks avoid downloading the entire archive. Matching
    # real/swap filenames share a group. DeepFake uses different source IDs.
    for archive, size in FACE_ARCHIVES.items():
        url = f"https://zenodo.org/records/22086398/files/{archive}.zip"
        stream = RangeFile(session, url, size, (12 * len(starts) + 12) * MIB)
        with zipfile.ZipFile(stream) as z:
            members = [i for i in z.infolist() if i.filename.startswith(f"{archive}/images/")
                       and i.filename.endswith(".png")]
            for start in starts:
                for item in members[start:start + 16]:
                    if item.file_size > 3 * MIB:
                        raise ValueError("Unexpected image size")
                    stem = Path(item.filename).stem
                    yield original_record(z.read(item), "real" if archive == "real" else "fake",
                                          FACE_SOURCE, None, {"category": archive,
                                          "source_path": item.filename, "crc32": item.CRC},
                                          group=f"segdeep-{stem}", directory=directory)
        print(f"SegDeep {archive}: {16 * len(starts)}", flush=True)


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    pilot = load_manifest(PILOT)
    pilot_partitions(pilot)
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=Retry(
            total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))))
        for name, records in (("portraits", portraits(session)), ("generators", genimage(session, pilot))):
            manifest = ROOT / f"{name}.jsonl"
            if not manifest.exists():
                pending = manifest.with_suffix(".pending.jsonl")
                write_manifest(list(records), pending)
                pending.replace(manifest)


if __name__ == "__main__":
    main()
