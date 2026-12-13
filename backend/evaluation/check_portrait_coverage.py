"""Audit how often the optional portrait comparison can be shown."""

from collections import Counter
import json

import cv2
import numpy as np
import torch

from backend.ai.image.face.pipeline import face_pipeline
from backend.ai.image.inference import image_inference
from backend.ai.image.specialists import ARTIFACT_DIR, Specialist, fingerprint
from .image_holdout import prepare
from .manifest import sha256_file
from .specialist_data import load_task
from .train_specialists import REPORTS, VARIANTS, breakdown


def run():
    artifact = ARTIFACT_DIR / "portrait.json"
    encoder = fingerprint(image_inference.model_info["checkpoint"])
    model = Specialist.load("portrait", encoder)
    rows = load_task("portrait").test
    report = {"artifact_sha256": sha256_file(artifact), "test": {}}
    for variant in VARIANTS:
        counts = {k: Counter() for k in ("real", "swap", "fake")}
        eligible, scores = [], []
        for row in rows:
            rgb = prepare(row.path, variant)
            rgb.thumbnail((1024, 1024))
            faces = face_pipeline.analyze(cv2.cvtColor(np.asarray(rgb), cv2.COLOR_RGB2BGR))
            n = faces["faces_detected"]
            status = {None: "unavailable", 0: "none", 1: "one"}.get(n, "multiple")
            counts[row.metadata["category"]][status] += 1
            if n == 1:
                with torch.inference_mode():
                    result = image_inference.predict(rgb, specialists=(model,))
                eligible.append(row)
                scores.append(result["specialist_scores"]["portrait"])
        report["test"][variant] = {
            "face_counts": counts, "coverage": len(eligible) / len(rows),
            "displayed_only": breakdown("portrait", eligible, scores)
            if all(counts[group]["one"] for group in counts) else None,
        }
        print(variant, counts, flush=True)
    (REPORTS / "portrait-coverage.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    run()
