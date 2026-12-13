"""Compare individual cached classifiers and train-only forensic baselines by generator."""

import argparse
import json
from dataclasses import asdict, replace
from pathlib import Path
from statistics import median
from time import perf_counter

from PIL import Image
from huggingface_hub import snapshot_download

from backend.ai.config import IMAGE_MODEL_NAME
from backend.ai.image.decision.scorer import REVIEW_BELOW
from backend.ai.image.forensics.spatial import measure
from backend.ai.image.inference import ImageInference, image_inference
from backend.ai.image.loaders.image_detector_loader import load_image_detector
from .image_benchmark import validate_image_split
from .image_fusion import fit_fusion_model, predict_fake_scores
from .image_pilot_variants import pilot_partitions, stress_probes
from .manifest import load_manifest, sha256_file
from .metrics import evaluate_binary_classification
from .splits import DatasetSplit

MODELS = {
    "Ateeqq/ai-vs-human-image-detector": "60e82406916921b823616bee33397baab38af3f0",
    "Smogy/SMOGY-Ai-images-detector": "fb9aadb85642d707f05b40191689d60f75b9a3e6",
}
FEATURES = ("ela", "noise", "edge_fraction", "laplacian_variance", "lbp_entropy_bits")


def metrics(rows, scores):
    guesses = ["fake" if value >= 0.5 else "real" for value in scores]
    return asdict(evaluate_binary_classification([r.label for r in rows], guesses, scores=scores))


def augment(records, directory):
    directory.mkdir(exist_ok=True)
    augmented = []
    for record in records:
        path = directory / f"{record.group_id}.jpg"
        with Image.open(record.path) as image:
            image.convert("RGB").save(path, quality=80)
        augmented.append(replace(record, path=str(path), transformations=("jpeg80",),
                                 sha256=sha256_file(path)))
    return tuple(augmented)


def run(manifest, destination, *, stress=False):
    partitions = pilot_partitions(load_manifest(manifest))
    splits = DatasetSplit(*(rows + augment(rows, manifest.parent / "jpeg80") for rows in partitions))
    validate_image_split(splits)
    # Each original and its recompression share a group. Every phase uses both
    # to expose format shortcuts. Only training labels fit the logistic models.
    if image_inference.model_info["name"] != IMAGE_MODEL_NAME:
        raise ValueError("Run the pilot with the default baseline checkpoint")
    detectors = {IMAGE_MODEL_NAME: image_inference}
    for name, revision in MODELS.items():
        source = snapshot_download(name, revision=revision, local_files_only=True)
        detectors[name] = ImageInference(load_image_detector(name, source))
    features, latencies = {}, {name: [] for name in detectors}
    def extract(rows, names):
        for row in rows:
            with Image.open(row.path) as im:
                values, _ = measure(im, is_jpeg=im.format == "JPEG")
            f = features.setdefault(row.path, dict(values["spatial"], ela=values["ela"]["max_difference"],
                                                   noise=values["noise"]["mean_noise"]))
            for name in names:
                start = perf_counter()
                f[name] = detectors[name].predict(row.path)["scores"]["fake"]
                latencies[name].append((perf_counter() - start) * 1000)
    extract(splits.train, [IMAGE_MODEL_NAME])
    learned = {name: fit_fusion_model(splits.train, features, keys)
               for name, keys in (("forensic_only", FEATURES), ("combined", (*FEATURES, IMAGE_MODEL_NAME)))}
    def scores(name, rows):
        if name in learned:
            return predict_fake_scores(learned[name], rows, features)
        return [features[r.path][name] for r in rows]
    extract(splits.validation, detectors)
    validation = {name: metrics(splits.validation, scores(name, splits.validation))
                  for name in [*detectors, *learned]}
    selected = max(validation, key=lambda n: (validation[n]["balanced_accuracy"], validation[n]["roc_auc"]))
    test_detectors = [name for name in detectors if name in (IMAGE_MODEL_NAME, selected)]
    extract(splits.test, test_detectors)
    result = {"source": str(manifest), "device": str(image_inference.device),
              "manifest_sha256": sha256_file(manifest), "review_below": REVIEW_BELOW,
              "models": {name: {"architecture": type(detector.model).__name__,
                                "labels": detector.labels, "revision": MODELS.get(name, "local")}
                         for name, detector in detectors.items()},
              "split_generators": [sorted({r.generator_family for r in rows}) for rows in partitions],
              "selection": "validation balanced accuracy; tie-break by ROC-AUC, then insertion order",
              "split_original_counts": list(map(len, partitions)), "validation": validation,
              "selected": selected, "test": {}, "classifier_median_ms": {}, "review_policy": {}}
    variants = {"native": partitions[2], "jpeg80": splits.test[len(partitions[2]):]}
    if stress:
        probes, browser = stress_probes(partitions[2], manifest.parent / "probes")
        result["chrome_version"] = browser
        extra = tuple(row for rows in probes.values() for row in rows)
        validate_image_split(DatasetSplit(splits.train, splits.validation, splits.test + extra))
        extract(extra, test_detectors)
        variants.update(probes)
    for name in dict.fromkeys([selected, IMAGE_MODEL_NAME]):
        result["test"][name] = {}
        for category, rows in variants.items():
            values = scores(name, rows)
            result["test"][name][category] = metrics(rows, values)
            if name in detectors:
                pairs = [(r, s) for r, s in zip(rows, values) if max(s, 1-s) >= REVIEW_BELOW]
                result["review_policy"].setdefault(name, {})[category] = {
                    "coverage": len(pairs) / len(rows), "inconclusive": len(rows) - len(pairs),
                    "selective_metrics": metrics(*zip(*pairs)) if pairs else None}
    result["classifier_median_ms"] = {name: median(values) for name, values in latencies.items()}
    result["validation_by_variant"] = {name: {category: metrics(rows, scores(name, rows))
        for category, rows in (("native", partitions[1]), ("jpeg80", splits.validation[len(partitions[1]):]))}
        for name in validation}
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(selected, destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stress", action="store_true", help="Include Chrome screenshot and controlled copy-move probes")
    parser.add_argument("--manifest", type=Path, default=Path("datasets/genimage-pilot/manifest.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("reports/image/genimage-pilot.json"))
    args = parser.parse_args()
    run(args.manifest, args.output, stress=args.stress)
