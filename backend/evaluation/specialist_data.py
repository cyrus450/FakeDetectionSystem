"""Leakage checks and fixed task-specific train, validation and test partitions."""

from collections import Counter
import hashlib
from pathlib import Path

from PIL import Image

from .image_benchmark import validate_image_split
from .image_holdout import checked_split
from .manifest import load_manifest
from .sample_image_holdout import DATASET, FACE_SOURCE, PILOT, REVISION, ROOT
from .sample_specialists import DIRECTORY, NEW_GENERATOR
from .splits import DatasetSplit

MANIFESTS = (PILOT, ROOT / "generators.jsonl", ROOT / "portraits.jsonl",
             DIRECTORY / "generation.jsonl", DIRECTORY / "faces.jsonl")


def portrait_partitions(previous, fresh):
    """Assign matching control/swap IDs together, independently of file order."""
    ids = {category: set() for category in ("real", "swap", "fake")}
    for row in fresh:
        category = row.metadata["category"]
        path = Path(row.metadata["source_path"])
        if (row.source != FACE_SOURCE or category not in ids or not path.stem.isdecimal()
                or path.parts != (category, "images", path.stem + ".png")
                or row.group_id != "segdeep-" + path.stem or row.group_id in ids[category]
                or row.label != ("real" if category == "real" else "fake")):
            raise ValueError("Invalid SegDeep source, group or label")
        ids[category].add(row.group_id)
    if (ids["real"] != ids["swap"] or ids["real"] & ids["fake"]
            or any(len(group) != 128 for group in ids.values())):
        raise ValueError("Incomplete or mismatched SegDeep sample")
    partitions = [list(previous), [], []]
    membership = {}
    for groups in (ids["real"], ids["fake"]):
        ordered = sorted(groups, key=lambda key: hashlib.sha256(f"v1/{key}".encode()).digest())
        for i, key in enumerate(ordered):
            membership[key] = 0 if i < 32 else 1 if i < 64 else 2
    for row in fresh:
        partitions[membership[row.group_id]].append(row)
    return DatasetSplit(*(tuple(rows) for rows in partitions))


def generation_partitions(previous, fresh):
    for row in fresh:
        folder, code = ("nature", 0) if row.label == "real" else ("ai", 1)
        source = Path(row.metadata["source_path"])
        if (row.source != DATASET or row.generator_family != NEW_GENERATOR
                or row.metadata["revision"] != REVISION or row.metadata["source_label"] != code
                or source.parts[:3] != (NEW_GENERATOR, "test", folder)
                or row.group_id != row.metadata["pixels"]):
            raise ValueError("Invalid GenImage provenance")
    if Counter(row.label for row in fresh) != {"real": 96, "fake": 96}:
        raise ValueError("Expected 96 photographs and 96 generated images")
    # Exclude the closely related SD 1.5 subset entirely.
    train = tuple(r for r in previous if r.generator_family in {"ADM", "BigGAN", "VQDM", "Midjourney"})
    validation = tuple(r for r in previous if r.generator_family in {"glide", "wukong"})
    return DatasetSplit(train, validation, tuple(fresh))


def load_task(task):
    pilot, generators, portraits = map(load_manifest, MANIFESTS[:3])
    generation = load_manifest(MANIFESTS[3])
    faces = load_manifest(MANIFESTS[4]) if task == "portrait" else []
    checked_split(pilot, generators, portraits)
    previous = pilot + generators + portraits
    seen_groups = {r.group_id for r in previous}
    pixels = {r.metadata.get("pixels", r.group_id) for r in previous}
    names = {Path(r.metadata["source_path"]).name for r in previous if r.source == DATASET and r.label == "real"}
    for row in generation + faces:
        with Image.open(row.path) as image:
            rgb = image.convert("RGB")
            digest = hashlib.sha256(f"{rgb.size}:".encode() + rgb.tobytes()).hexdigest()
        if (digest != row.metadata["pixels"] or digest in pixels
                or row.group_id in seen_groups or row.transformations):
            raise ValueError("Unexpected or repeated source in fresh data")
        pixels.add(digest)
        if row.source == DATASET and row.label == "real":
            name = Path(row.metadata["source_path"]).name
            if name in names:
                raise ValueError("Duplicate source photograph")
            names.add(name)
    if task == "generation":
        split = generation_partitions(pilot + generators, generation)
    elif task == "portrait":
        split = portrait_partitions(portraits, faces)
    else:
        raise ValueError("Unknown specialist task")
    validate_image_split(split)
    return split
