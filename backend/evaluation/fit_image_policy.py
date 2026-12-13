"""Select score transforms on earlier development images, excluding the release set."""

import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.utils.class_weight import compute_sample_weight

from backend.ai.image.inference import image_inference
from backend.ai.image.specialists import ARTIFACT_DIR, Specialist, TASKS, fingerprint
from .manifest import sha256_file
from .specialist_data import load_task
from .train_specialists import extract, VARIANTS


def fit(x, y, kind):
    if kind == "raw":
        return [1., 0., 0.]
    width = 1 if kind == "scaled" else 2
    estimator = LogisticRegression(C=1., class_weight="balanced", max_iter=500)
    estimator.fit(x[:, :width], y)
    return [estimator.coef_[0, 0], estimator.coef_[0, -1] if width == 2 else 0., estimator.intercept_[0]]


def select(head):
    split = load_task(head.task)
    rows = split.validation + split.test
    data = extract(image_inference, rows, (head.layer,))
    scores = np.concatenate([np.column_stack([head.scores(matrix[head.layer]), base])
                             for matrix, base in data.values()]).clip(1e-6, 1 - 1e-6)
    x = np.log(scores / (1 - scores))
    y = np.tile([int(r.label == "fake") for r in rows], len(VARIANTS))
    groups = np.tile([r.group_id for r in rows], len(VARIANTS))
    weights = compute_sample_weight("balanced", y)
    candidates = {}
    for kind in ("raw", "scaled", "combined"):
        pred = np.empty(len(y))
        for train, valid in StratifiedGroupKFold(5, shuffle=True, random_state=42).split(x, y, groups):
            a, b, bias = fit(x[train], y[train], kind)
            pred[valid] = 1 / (1 + np.exp(-(x[valid] @ [a, b] + bias)))
        candidates[kind] = float(np.average((pred - y) ** 2, weights=weights))
    best = min(candidates, key=candidates.get)
    return {"head_sha256": sha256_file(ARTIFACT_DIR / f"{head.task}.json"),
            "originals": len(rows), "development_brier": candidates, "selected": best,
            "weights": fit(x, y, best)}


if __name__ == "__main__":
    encoder = fingerprint(image_inference.model_info["checkpoint"])
    policy = {"version": "1.0", "encoder": encoder}
    for task in TASKS:
        policy[task] = select(Specialist.load(task, encoder))
        print(task, policy[task], flush=True)
    Path("backend/ai/image/decision/policy.json").write_text(json.dumps(policy, indent=2) + "\n")
