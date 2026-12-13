"""Out-of-generator test with fixed checkpoints and two prespecified input variants."""

from dataclasses import replace
import json
from pathlib import Path
from time import perf_counter

from huggingface_hub import snapshot_download
import torch

from backend.ai.config import IMAGE_MODEL_NAME
from backend.ai.image.decision.scorer import REVIEW_BELOW
from backend.ai.image.inference import ImageInference, image_inference
from backend.ai.image.loaders.image_detector_loader import load_image_detector
from .image_fusion import fit_fusion_model, predict_fake_scores
from .image_holdout import checked_split, evaluate, paired_interval, prepare, select
from .manifest import load_manifest, sha256_file
from .run_image_pilot import MODELS
from .sample_image_holdout import DATASET, FACE_SOURCE, GENERATORS, PILOT, ROOT

VARIANTS = ("native", "jpeg80_256")
OUTPUT = Path("reports/image/independent-holdout.json")
FUSION = "logistic_fusion"


@torch.inference_mode()
def batch_scores(detector, images):
    inputs = detector.processor(images=images, return_tensors="pt").to(detector.device)
    logits = detector.model(**inputs).logits
    if logits.shape != (len(images), 2) or not torch.isfinite(logits).all().item():
        raise ValueError("Invalid classifier batch")
    fake = next(i for i, label in detector.labels.items() if label == "fake")
    return logits.softmax(1)[:, fake].cpu().tolist()


def extract(rows, detectors, timings):
    scores = {}
    for variant in VARIANTS:
        values = {name: [] for name in detectors}
        for start in range(0, len(rows), 8):
            batch = rows[start:start+8]
            images = [prepare(r.path, variant) for r in batch]
            for name, detector in detectors.items():
                t = perf_counter()
                predictions = batch_scores(detector, images)
                timings[name] += perf_counter() - t
                if not start:
                    # Check preprocessing and label parity against single-image inference.
                    single = detector.predict(images[0])["scores"]["fake"]
                    if abs(single - predictions[0]) > 0.001:
                        raise ValueError(f"Batch and single-score mismatch for {name}")
                values[name].extend(predictions)
        scores[variant] = values
        print(f"Scored {len(rows)} {variant} images", flush=True)
    return scores


def fusion_rows(rows, scores, names):
    expanded, features = [], {}
    for variant, by_model in scores.items():
        for i, row in enumerate(rows):
            key = f"{row.path}#{variant}"
            expanded.append(replace(row, path=key))
            features[key] = {name: by_model[name][i] for name in names}
    return expanded, features


def add_fusion(rows, scores, model):
    for variant, values in scores.items():
        matrix = fusion_rows(rows, {variant: values}, model.feature_names)
        values[FUSION] = predict_fake_scores(model, *matrix)


def report_cohort(rows, values, selected, *, compare=False):
    report = {name: evaluate(rows, scores) for name, scores in values.items()}
    reference = values[IMAGE_MODEL_NAME]
    if compare:
        report["selected_vs_default"] = paired_interval(rows, reference, values[selected])
    decided = [(r, s) for r, s in zip(rows, reference) if max(s, 1 - s) >= REVIEW_BELOW]
    report["default_review"] = {
        "coverage": len(decided) / len(rows), "inconclusive": len(rows) - len(decided),
        "decided_only": evaluate(*zip(*decided)) if decided else None,
    }
    return report


def run():
    files = (PILOT, ROOT / "generators.jsonl", ROOT / "portraits.jsonl")
    split = checked_split(*(load_manifest(path) for path in files))
    if image_inference.model_info["name"] != IMAGE_MODEL_NAME:
        raise ValueError("Use the default checkpoint for this experiment")
    detectors = {IMAGE_MODEL_NAME: image_inference}
    for name, revision in MODELS.items():
        source = snapshot_download(name, revision=revision, local_files_only=True)
        detectors[name] = ImageInference(load_image_detector(name, source))
    timings = dict.fromkeys(detectors, 0.0)
    training = extract(split.train, detectors, timings)
    fusion = fit_fusion_model(*fusion_rows(split.train, training, detectors), tuple(detectors))
    validation = extract(split.validation, detectors, timings)
    add_fusion(split.validation, validation, fusion)
    metrics = {name: {variant: evaluate(split.validation, by_model[name])
                      for variant, by_model in validation.items()} for name in [*detectors, FUSION]}
    selected = select(metrics)
    print("Validation selection", selected, flush=True)
    report = {
        "device": str(image_inference.device),
        "manifest_sha256": {str(path): sha256_file(path) for path in files},
        "checkpoint_revisions": {IMAGE_MODEL_NAME: sha256_file(
            Path(image_inference.model_info["checkpoint"]) / "model.safetensors"), **MODELS},
        "split_original_counts": [len(split.train), len(split.validation), len(split.test)],
        "selection": "Highest mean validation balanced accuracy over variants, then mean ROC-AUC",
        "binary_threshold": 0.5, "review_below": REVIEW_BELOW, "selected": selected,
        "validation": metrics, "test": {},
    }
    test = extract(split.test, detectors, timings)
    add_fusion(split.test, test, fusion)
    total = sum(report["split_original_counts"]) * len(VARIANTS)
    report["batch8_ms_per_image"] = {name: t * 1000 / total for name, t in timings.items()}
    for variant, values in test.items():
        results = report["test"][variant] = {}
        for group in ("generators", *GENERATORS, "swap", "fake"):
            if group in ("swap", "fake"):
                indices = [i for i, r in enumerate(split.test)
                           if r.source == FACE_SOURCE and r.metadata["category"] in ("real", group)]
            else:
                indices = [i for i, r in enumerate(split.test)
                           if r.source == DATASET and (group == "generators" or group == r.generator_family)]
            rows = [split.test[i] for i in indices]
            scores = {name: [predictions[i] for i in indices] for name, predictions in values.items()}
            results[group] = report_cohort(rows, scores, selected, compare=group == "generators")
    OUTPUT.parent.mkdir(exist_ok=True, parents=True)
    OUTPUT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(OUTPUT)


if __name__ == "__main__":
    run()
