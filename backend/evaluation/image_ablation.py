"""Validation-only ablations for existing image signal groups."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from typing import Callable, Mapping, Sequence

from .image_features import selected_features
from .metrics import BinaryEvaluation, evaluate_binary_classification
from .splits import DatasetSplit
from .timing import LatencySummary


@dataclass(frozen=True)
class AblationSpec:
    name: str
    groups: tuple[str, ...]


DEFAULT_IMAGE_ABLATIONS = (
    AblationSpec("classifier", ("classifier",)),
    AblationSpec("classifier_ela", ("classifier", "ela")),
    AblationSpec("classifier_jpeg", ("classifier", "jpeg")),
    AblationSpec("classifier_noise", ("classifier", "noise")),
    AblationSpec("classifier_face", ("classifier", "face")),
    AblationSpec("classifier_forensics", ("classifier", "ela", "jpeg", "noise")),
    AblationSpec("classifier_all_available", ("classifier", "ela", "jpeg", "noise", "face")),
)


ScoreFactory = Callable[[tuple[str, ...], Sequence[Mapping[str, float]], Sequence[str]], Callable[[Mapping[str, float]], float]]


@dataclass(frozen=True)
class AblationResult:
    name: str
    feature_names: tuple[str, ...]
    metrics: BinaryEvaluation
    latency: LatencySummary
    samples: int


def run_validation_ablations(
    split: DatasetSplit,
    features_by_path: Mapping[str, Mapping[str, float]],
    score_factory: ScoreFactory,
    specs: Sequence[AblationSpec] = DEFAULT_IMAGE_ABLATIONS,
    *,
    threshold: float = 0.5,
) -> tuple[AblationResult, ...]:
    """Fit each candidate using train data and report only validation metrics."""

    if not 0 < threshold < 1:
        raise ValueError("threshold must be between zero and one")
    train_rows = _rows(split.train, features_by_path)
    validation_rows = _rows(split.validation, features_by_path)
    if not train_rows or not validation_rows:
        raise ValueError("ablation requires non-empty train and validation splits")

    train_features, train_labels = zip(*train_rows)
    results = []
    for spec in specs:
        names = selected_features(spec.groups)
        scorer = score_factory(names, train_features, train_labels)
        scores, latencies = _score_rows(validation_rows, scorer)
        labels = [label for _, label in validation_rows]
        predictions = ["fake" if score >= threshold else "real" for score in scores]
        results.append(
            AblationResult(
                name=spec.name,
                feature_names=names,
                metrics=evaluate_binary_classification(labels, predictions, scores=scores),
                latency=_latency(latencies),
                samples=len(labels),
            )
        )
    return tuple(results)


def write_ablation_results(results: Sequence[AblationResult], path: str | Path) -> Path:
    """Persist reproducible validation results only when the caller requests it."""

    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as file:
        json.dump([asdict(result) for result in results], file, indent=2, sort_keys=True)
    return destination


def _rows(records, features_by_path):
    rows = []
    for record in records:
        try:
            features = features_by_path[record.path]
        except KeyError as error:
            raise ValueError(f"missing features for {record.path}") from error
        rows.append((features, record.label or ""))
    return rows


def _score_rows(rows, scorer):
    scores, latencies = [], []
    for features, _ in rows:
        started = perf_counter()
        score = float(scorer(features))
        latencies.append((perf_counter() - started) * 1000)
        if not 0 <= score <= 1:
            raise ValueError("ablation scorer must return a fake probability in [0, 1]")
        scores.append(score)
    return scores, latencies


def _latency(values):
    values = tuple(values)
    return LatencySummary(values, mean(values), median(values), min(values), max(values))
