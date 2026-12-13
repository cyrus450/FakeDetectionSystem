"""Validate the pinned pilot and prepare matched, test-only stress probes."""

from collections import Counter
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import subprocess

from PIL import Image

from .image_benchmark import validate_image_manifest
from .manifest import sha256_file
from .sample_genimage import DATASET, FAMILIES, REVISION


def pilot_partitions(records):
    """Reject duplicate originals and invalid provenance before writing derivatives."""
    records = validate_image_manifest(records)
    counts, groups, source_names = Counter(), set(), set()
    for row in records:
        family = row.generator_family
        source = Path(row.metadata.get("source_path", ""))
        folder, label = ("nature", 0) if row.label == "real" else ("ai", 1)
        if (row.source != DATASET or row.metadata.get("revision") != REVISION
                or row.metadata.get("source_label") != label or family not in FAMILIES
                or source.parts[:3] != (family, "test", folder) or row.transformations):
            raise ValueError("Unexpected pilot provenance or label")
        with Image.open(row.path) as image:
            rgb = image.convert("RGB")
            digest = hashlib.sha256(f"{rgb.size}:".encode() + rgb.tobytes()).hexdigest()
        identity = (folder, source.name) if label == 0 else (family, str(source))
        if digest != row.group_id or digest in groups or identity in source_names:
            raise ValueError("Invalid or duplicate pilot original")
        groups.add(digest)
        source_names.add(identity)
        counts[family, row.label] += 1
    if len(counts) != 2 * len(FAMILIES) or len(set(counts.values())) != 1:
        raise ValueError("Expected balanced samples from all pilot generators")
    return tuple(tuple(r for r in records if r.generator_family in families)
                 for families in (("ADM", "BigGAN"), ("stable_diffusion_v_1_5",), ("glide",)))


def stress_probes(test, directory):
    """Keep screenshot content labels and score controlled copy-moves separately."""
    directory.mkdir(exist_ok=True)
    shots = [(row.path, str(directory / f"{row.group_id}-screen.png")) for row in test]
    renderer = Path(__file__).with_name("image_screenshots.cjs")
    browser = subprocess.run(["node", str(renderer)], input=json.dumps(shots),
                             text=True, stdout=subprocess.PIPE, check=True, timeout=120)
    screens = tuple(replace(row, path=path, sha256=sha256_file(path), transformations=("chrome640x480",))
                    for row, (_, path) in zip(test, shots))
    edits = []
    for row in test:
        if row.label != "real":
            continue
        with Image.open(row.path) as original:
            image = original.convert("RGB")
        w, h = image.width // 3, image.height // 3
        for label, category in (("real", "control"), ("fake", "copy_move")):
            if label == "fake":
                patch = image.crop((0, 0, w, h))
                image.paste(patch, (w, h))
            path = directory / f"{row.group_id}-{category}.png"
            image.save(path)
            edits.append(replace(row, label=label, path=str(path), sha256=sha256_file(path),
                                 transformations=(category, "png"),
                                 metadata={**row.metadata, "category": category}))
        if edits[-1].sha256 == edits[-2].sha256:
            raise ValueError("Copy-move did not alter the control")
    return {"screenshot": screens, "copy_move_vs_control": tuple(edits)}, browser.stdout.strip()
