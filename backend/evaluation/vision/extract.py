"""Run all candidates on a fixed manifest, without reading the app's upload store."""

import hashlib
import io
import json
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image

from backend.ai.image.face.pipeline import face_pipeline
from backend.ai.image.inference import image_inference
from backend.ai.image.model_loader import image_loader
from backend.ai.image.origin.visual import inspect_batch
from backend.ai.image.specialists import pooled_features

from .sample import ROOT

CACHE = ROOT / "evidence.jsonl"


def records():
    seen = set()
    for f in (
        sorted(ROOT.glob("train-*.jsonl"))
        + sorted(ROOT.glob("validation-*.jsonl"))
        + sorted(ROOT.glob("test-*.jsonl"))
        + sorted(Path("datasets/image-release").glob("*.jsonl"))
        + sorted(Path("datasets/vision-extra").glob("*.jsonl"))
    ):
        for line in f.read_text().splitlines():
            r = json.loads(line)
            if "pixels" in r:
                split = "source" if f.stem in ("validation-2", "validation-3") else r["split"]
                name = r["model"]
                key = r["pixels"]
            else:
                split = (
                    "portrait"
                    if f.stem == "portrait"
                    else "fresh"
                    if f.parent.name == "vision-extra"
                    else "genimage"
                )
                name = r["metadata"]["category"] if split == "portrait" else f.stem
                key = r["metadata"]["pixels"]
            if key in seen:
                continue
            seen.add(key)
            im = Image.open(r["path"]).convert("RGB")
            if "pixels" in r and hashlib.sha256(im.tobytes()).hexdigest() != key:
                raise ValueError("Changed pixels")
            info = {"key": key, "split": split, "label": int(r["label"] == "fake"), "generator": name}
            yield info, im
            if split == "test":
                buf = io.BytesIO()
                im.resize((384, 384)).save(buf, "JPEG", quality=80)
                yield {**info, "split": "jpeg"}, Image.open(buf).convert("RGB")


@torch.inference_mode()
def score(batch):
    rows, images = zip(*batch)
    faces = []
    for im in images:
        small = im.copy()
        small.thumbnail((1024, 1024), Image.Resampling.BICUBIC)
        face = face_pipeline.analyze(cv2.cvtColor(np.asarray(small), cv2.COLOR_RGB2BGR))
        if face["status"] != "measured":
            raise ValueError("Missing face model")
        faces.append(face)
    visual = inspect_batch(images, faces)
    detector = image_inference
    x = detector.processor(images=list(images), return_tensors="pt").to(detector.device)
    result = detector.model(**x, output_hidden_states=True)
    reference = result.logits.softmax(-1)[:, 0].tolist()
    specialists = {
        h.task: h.scores(pooled_features(result.hidden_states, h.layer)).tolist()
        for h in image_loader.specialists
    }
    for i, (r, v, f) in enumerate(zip(rows, visual, faces)):
        yield {
            **r,
            **v,
            "reference": reference[i],
            **{k: arr[i] for k, arr in specialists.items()},
            "heights": [x["quality"]["face_height"] / min(f["coordinate_size"]) for x in f["faces"]],
        }


def main():
    if not all(
        (ROOT / f"{s}-{n}.jsonl").exists() for s, n in [("train", 2), ("validation", 3), ("test", 1)]
    ):
        raise ValueError("Incomplete sample")
    started = time.monotonic()
    done = set()
    if CACHE.exists():
        done = {(r["key"], r["split"]) for r in map(json.loads, CACHE.read_text().splitlines())}
    batch = []
    with CACHE.open("a") as out:
        for row, image in records():
            if (row["key"], row["split"]) in done:
                continue
            batch.append((row, image))
            if len(batch) == 8:
                for r in score(batch):
                    out.write(json.dumps(r, allow_nan=False) + "\n")
                    done.add((r["key"], r["split"]))
                out.flush()
                print(len(done), row["split"], round(time.monotonic() - started, 2), flush=True)
                batch = []
        if batch:
            for r in score(batch):
                out.write(json.dumps(r, allow_nan=False) + "\n")
    print(Counter(r["split"] for r in map(json.loads, CACHE.read_text().splitlines())))


if __name__ == "__main__":
    main()
