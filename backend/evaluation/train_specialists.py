"""Train small image classifiers on a frozen encoder. No updates to neural weights."""

import argparse
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import torch

from backend.ai.config import IMAGE_MODEL_NAME
from backend.ai.image.specialists import (
    ARTIFACT_DIR, LAYERS, TASKS, Specialist, fingerprint, pooled_features,
)
from .image_holdout import evaluate, prepare
from .manifest import sha256_file
from .specialist_data import MANIFESTS, load_task

VARIANTS = ("native", "jpeg80_256")
REPORTS = Path("reports/image")


@torch.inference_mode()
def extract(detector, rows, layers=LAYERS):
    """Collect candidate features and baseline scores in a single forward per batch."""
    results = {}
    for variant in VARIANTS:
        features = {layer: [] for layer in layers}
        baseline = []
        for start in range(0, len(rows), 8):
            images = [prepare(row.path, variant) for row in rows[start:start+8]]
            inputs = detector.processor(images=images, return_tensors="pt").to(detector.device)
            output = detector.model(**inputs, output_hidden_states=True)
            baseline.extend(output.logits.softmax(dim=1)[:, 0].cpu().tolist())
            for layer in layers:
                features[layer].append(pooled_features(output.hidden_states, layer))
        results[variant] = ({key: np.concatenate(parts) for key, parts in features.items()}, baseline)
    return results


def fit(task, layer, strength, encoder, matrix, labels):
    # Fold the training-only standardization into the coefficients for inference.
    scaler = StandardScaler()
    x = scaler.fit_transform(matrix.astype(np.float64))
    model = LogisticRegression(C=strength, class_weight="balanced", max_iter=1000).fit(x, labels)
    coef = model.coef_[0] / scaler.scale_
    bias = float(model.intercept_[0] - coef @ scaler.mean_)
    specialist = Specialist(task, layer, coef, bias, encoder)
    if not np.allclose(specialist.scores(matrix), model.predict_proba(x)[:, 1], atol=1e-7):
        raise ValueError("Exported scores differ from fitted classifier")
    return specialist


def breakdown(task, rows, scores):
    if task == "generation":
        return {"generation": evaluate(rows, scores)}
    results = {}
    for category in ("swap", "fake"):
        subset = [(r, score) for r, score in zip(rows, scores, strict=True)
                  if r.metadata["category"] in ("real", category)]
        results[category] = evaluate(*zip(*subset))
    return results


def selection_key(metrics):
    return (min(m["balanced_accuracy"] for m in metrics),
            mean(m["balanced_accuracy"] for m in metrics),
            mean(m["roc_auc"] for m in metrics))


def choose(task, encoder, split, train, validation):
    labels = np.tile([int(row.label == "fake") for row in split.train], len(VARIANTS))
    candidates = {}
    heads = {}
    for layer in LAYERS:
        matrix = np.concatenate([train[v][0][layer] for v in VARIANTS])
        for strength in (0.001, 0.01, 0.1):
            head = fit(task, layer, strength, encoder, matrix, labels)
            metrics = []
            for variant in VARIANTS:
                scores = head.scores(validation[variant][0][layer])
                metrics.extend(breakdown(task, split.validation, scores).values())
            key = f"layer_{layer}_C_{strength}"
            heads[key] = head
            candidates[key] = selection_key(metrics)
    best = max(candidates, key=candidates.get)
    return heads[best], best, candidates


def comparison(task, rows, data, head):
    report = {}
    for variant, (features, baseline) in data.items():
        scores = head.scores(features[head.layer])
        report[variant] = {"default": breakdown(task, rows, baseline),
                           "specialist": breakdown(task, rows, scores)}
    return report


def run(task):
    from backend.ai.image.inference import image_inference as detector

    if detector.model_info["name"] != IMAGE_MODEL_NAME or detector.labels != {0: "fake", 1: "real"}:
        raise ValueError("Specialists require the project's original SigLIP checkpoint")
    encoder = fingerprint(detector.model_info["checkpoint"])
    split = load_task(task)
    counts = [len(split.train), len(split.validation), len(split.test)]
    print(task, counts, detector.device, flush=True)
    started = perf_counter()
    train = extract(detector, split.train)
    validation = extract(detector, split.validation)
    head, best, candidates = choose(task, encoder, split, train, validation)
    print("Selected on validation:", best, candidates[best], flush=True)
    head.save()
    loaded = Specialist.load(task, encoder)
    report = {
        "task": task, "device": str(detector.device), "encoder": encoder, "checkpoint": IMAGE_MODEL_NAME,
        "artifact_sha256": sha256_file(ARTIFACT_DIR / f"{task}.json"),
        "manifest_sha256": {str(p): sha256_file(p) for p in (MANIFESTS if task == "portrait" else MANIFESTS[:4])},
        "train_validation_test_originals": counts, "threshold": 0.5,
        "selection": "Maximize worst balanced accuracy, then mean balanced accuracy, then mean AUC across validation conditions",
        "validation_candidates": candidates, "selected": best,
        "validation": comparison(task, split.validation, validation, loaded),
    }
    test = extract(detector, split.test, (loaded.layer,))
    report["test"] = comparison(task, split.test, test, loaded)
    report["elapsed_seconds"] = perf_counter() - started
    REPORTS.mkdir(parents=True, exist_ok=True)
    path = REPORTS / f"specialist-{task}.json"
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(path, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=TASKS)
    run(parser.parse_args().task)
