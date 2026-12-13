"""Check provenance and compare frozen classifiers on disjoint image cohorts."""

from collections import Counter
from dataclasses import asdict
import hashlib
from io import BytesIO
from pathlib import Path
from statistics import mean

import numpy as np
from PIL import Image, ImageOps

from .image_benchmark import validate_image_split
from .image_pilot_variants import pilot_partitions
from .metrics import evaluate_binary_classification
from .sample_image_holdout import DATASET, FACE_SOURCE, GENERATORS, REVISION
from .splits import DatasetSplit


def checked_split(pilot, generators, portraits):
    train, validation, old_test = pilot_partitions(pilot)
    # The entire earlier pilot is development data for this separate experiment.
    split = DatasetSplit(train, validation + old_test, tuple(generators) + tuple(portraits))
    validate_image_split(split)
    seen = {r.group_id for r in pilot}
    names = {Path(r.metadata["source_path"]).name for r in pilot if r.label == "real"}
    counts = Counter()
    pairs = {"real": set(), "swap": set(), "fake": set()}
    for r in split.test:
        meta = r.metadata
        path = Path(meta["source_path"])
        with Image.open(r.path) as image:
            rgb = image.convert("RGB")
            digest = hashlib.sha256(f"{rgb.size}:".encode() + rgb.tobytes()).hexdigest()
        if digest in seen or digest != meta["pixels"] or r.transformations:
            raise ValueError("Duplicate, altered or derived holdout original")
        seen.add(digest)
        if r.source == DATASET:
            family = r.generator_family
            code, folder = (0, "nature") if r.label == "real" else (1, "ai")
            if (family not in GENERATORS or meta["revision"] != REVISION or meta["source_label"] != code
                    or path.parts[:3] != (family, "test", folder) or r.group_id != digest):
                raise ValueError("Unexpected generator provenance")
            if code == 0:
                if path.name in names:
                    raise ValueError("Repeated ImageNet source")
                names.add(path.name)
            counts[family, r.label] += 1
        elif r.source == FACE_SOURCE:
            category = meta["category"]
            if (category not in pairs or path.parts != (category, "images", path.name)
                    or r.label != ("real" if category == "real" else "fake")
                    or r.group_id != f"segdeep-{path.stem}" or r.group_id in pairs[category]):
                raise ValueError("Unexpected portrait provenance")
            pairs[category].add(r.group_id)
        else:
            raise ValueError("Unknown image source")
    if counts != Counter({(g, label): 64 for g in GENERATORS for label in ("real", "fake")}):
        raise ValueError("Incomplete generator cohort")
    if (pairs["real"] != pairs["swap"] or pairs["real"] & pairs["fake"]
            or any(len(ids) != 48 for ids in pairs.values())):
        raise ValueError("Incomplete or mismatched portrait cohort")
    return split


def prepare(path, variant):
    with Image.open(path) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
    if variant == "native":
        return image
    if variant != "jpeg80_256":
        raise ValueError("Unknown image variant")
    # Common geometry, resampling, chroma subsampling and codec for both labels.
    image = ImageOps.fit(image, (256, 256), method=Image.Resampling.LANCZOS)
    buffer = BytesIO()
    image.save(buffer, "JPEG", quality=80, subsampling=2)
    buffer.seek(0)
    with Image.open(buffer) as decoded:
        return decoded.convert("RGB")


def evaluate(rows, scores, threshold=0.5):
    if len(rows) != len(scores) or not all(0 <= s <= 1 for s in scores):
        raise ValueError("Need one finite probability per image")
    guesses = ["fake" if s >= threshold else "real" for s in scores]
    return asdict(evaluate_binary_classification([r.label for r in rows], guesses, scores=scores))


def select(validation):
    # Equal weight to native and format-matched inputs, one vote per original
    # per variant. Do not choose models, thresholds or variants on the holdout.
    return max(validation, key=lambda name: tuple(
        mean(v[metric] for v in validation[name].values()) for metric in ("balanced_accuracy", "roc_auc")))


def paired_interval(rows, reference, candidate):
    """Paired stratified bootstrap in accuracy points for balanced generator sets."""
    buckets = {}
    for row, a, b in zip(rows, reference, candidate, strict=True):
        positive = row.label == "fake"
        diff = int((b >= 0.5) == positive) - int((a >= 0.5) == positive)
        buckets.setdefault((row.generator_family, row.label), []).append(diff)
    rng = np.random.default_rng(42)
    draws = sum(rng.choice(v, size=(4000, len(v))).sum(axis=1) for v in buckets.values())
    return {"difference_pp": 100 * sum(map(sum, buckets.values())) / len(rows),
            "bootstrap_95_pp": np.percentile(100 * draws / len(rows), [2.5, 97.5]).tolist()}
