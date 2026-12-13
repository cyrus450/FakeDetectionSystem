"""Audit the frozen, routed upload pipeline on unused originals and matched copies."""

from collections import Counter
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
from PIL import Image

from .image_benchmark import validate_image_manifest
from .image_holdout import evaluate, prepare
from .manifest import load_manifest, sha256_file
from .sample_image_holdout import DATASET, FACE_SOURCE, REVISION
from .sample_image_release import DIRECTORY, FAMILIES
from .specialist_data import MANIFESTS

FILES = [DIRECTORY / f"{key}.jsonl" for key in ("portrait", *FAMILIES)]


def checked_records():
    prior = [r for p in MANIFESTS for r in load_manifest(p)]
    rows = validate_image_manifest(r for p in FILES for r in load_manifest(p))
    groups = {r.group_id for r in prior}
    pixels = {r.metadata.get("pixels", r.group_id) for r in prior}
    names = {Path(r.metadata["source_path"]).name for r in prior if r.source == DATASET and r.label == "real"}
    portraits = {k: set() for k in ("real", "swap", "fake")}
    counts = Counter()
    for row in rows:
        with Image.open(row.path) as image:
            rgb = image.convert("RGB")
            digest = hashlib.sha256(f"{rgb.size}:".encode() + rgb.tobytes()).hexdigest()
        info = row.metadata
        path = Path(info["source_path"])
        if digest != info["pixels"] or digest in pixels or row.group_id in groups or row.transformations:
            raise ValueError(f"Altered or repeated sample {path}")
        pixels.add(digest)
        if row.source == FACE_SOURCE:
            cat = info["category"]
            if (cat not in portraits or path.parts != (cat, "images", path.stem + ".png")
                    or row.label != ("real" if cat == "real" else "fake")
                    or row.group_id != "segdeep-" + path.stem or row.group_id in portraits[cat]):
                raise ValueError("Unexpected portrait provenance")
            portraits[cat].add(row.group_id)
        elif row.source == DATASET:
            family = row.generator_family
            code, folder = (0, "nature") if row.label == "real" else (1, "ai")
            if (family not in FAMILIES or info["revision"] != REVISION or info["source_label"] != code
                    or path.parts[:3] != (family, "test", folder) or row.group_id != digest):
                raise ValueError("Unexpected generator provenance")
            if not code:
                if path.name in names:
                    raise ValueError("Repeated source photograph")
                names.add(path.name)
            counts[family, row.label] += 1
        else:
            raise ValueError("Unknown source")
    if (counts != Counter({(g, label): 48 for g in FAMILIES for label in ("real", "fake")})
            or any(len(p) != 48 for p in portraits.values()) or portraits["real"] != portraits["swap"]
            or portraits["fake"] & portraits["real"]):
        raise ValueError("Unbalanced or mismatched cohort")
    return rows


def summarize(records):
    rows, reports = zip(*records)
    auto = [(r, d) for r, d in records if not d["manual_review"]]
    return {"n": len(rows), "routes": dict(Counter(d["task"] for d in reports)),
            "reference": evaluate(rows, [d["base"] for d in reports]),
            "routed": evaluate(rows, [d["components"]["fake"] for d in reports]),
            "review": len(rows) - len(auto),
            "review_by_class": dict(Counter(r.label for r, d in records if d["manual_review"])),
            "decided": evaluate([r for r, d in auto], [d["components"]["fake"] for r, d in auto]) if auto else None}


def main():
    rows = checked_records()
    from backend.ai.image.pipeline import image_pipeline
    from backend.ai.image.decision.scorer import POLICY, REVIEW_BELOW
    if len(image_pipeline.specialists) != 2:
        raise ValueError("Both verified specialists required")
    summary = {"policy": POLICY, "threshold": REVIEW_BELOW, "manifest": {p.name: sha256_file(p) for p in FILES}}
    for variant in ("native", "jpeg80_256"):
        latencies, records = [], []
        with TemporaryDirectory() as temp:
            for row in rows:
                path = row.path
                if variant != "native":
                    path = Path(temp) / "matched.png"
                    prepare(row.path, variant).save(path)
                start = perf_counter()
                report = image_pipeline.analyze(path)
                latencies.append((perf_counter() - start) * 1000)
                decision = report["decision"]
                if decision["task"] == "fallback" or report["face_analysis"]["status"] != "measured":
                    raise ValueError("Degraded pipeline")
                records.append((row, {**decision, "base": report["ai_detector"]["scores"]["fake"]}))
                if len(records) % 48 == 0:
                    print(variant, len(records), round(np.median(latencies)), "ms", flush=True)
        cohorts = {"Generation": [(r, d) for r, d in records if r.source == DATASET]}
        for f in FAMILIES:
            cohorts[f] = [(r, d) for r, d in records if r.generator_family == f]
        for label, category in (("Face swaps", "swap"), ("Other face edits", "fake")):
            cohorts[label] = [(r, d) for r, d in records if r.source == FACE_SOURCE
                              and r.metadata["category"] in ("real", category)]
        summary[variant] = {k: summarize(v) for k, v in cohorts.items()}
        summary[variant]["latency_ms_p50_p95"] = np.percentile(latencies, [50, 95]).tolist()
    dest = Path("reports/image/release.json")
    dest.parent.mkdir(exist_ok=True, parents=True)
    pending = dest.with_suffix(".pending")
    pending.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    pending.replace(dest)


if __name__ == "__main__":
    main()
