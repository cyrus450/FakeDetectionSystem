"""Evaluation-only learned fusion for existing image features."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from typing import Mapping, Sequence

import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .metrics import BinaryEvaluation, evaluate_binary_classification
from .splits import DatasetSplit
from .timing import LatencySummary


@dataclass
class FittedFusionModel:
    model_type: str
    feature_names: tuple[str, ...]
    estimator: object


@dataclass(frozen=True)
class FusionCandidate:
    model_type: str
    threshold: float
    validation: BinaryEvaluation


@dataclass
class FusionSelection:
    selected: FittedFusionModel
    selected_threshold: float
    candidates: tuple[FusionCandidate, ...]


@dataclass(frozen=True)
class FusionEvaluation:
    metrics: BinaryEvaluation
    latency: LatencySummary
    samples: int


def fit_fusion_model(
    records,
    features_by_path: Mapping[str, Mapping[str, float | None]],
    feature_names: Sequence[str],
    *,
    model_type: str = "logistic_regression",
    seed: int = 42,
) -> FittedFusionModel:
    """Fit one deterministic fusion candidate using training records only."""

    names = tuple(feature_names)
    matrix, labels = _matrix(records, features_by_path, names)
    if len(set(labels)) != 2:
        raise ValueError("fusion training requires both real and fake labels")

    if model_type == "logistic_regression":
        estimator = make_pipeline(
            StandardScaler(), LogisticRegression(random_state=seed, max_iter=1000)
        )
    elif model_type == "random_forest":
        estimator = RandomForestClassifier(
            n_estimators=100, random_state=seed, n_jobs=1
        )
    else:
        raise ValueError("model_type must be logistic_regression or random_forest")

    # Fit preprocessing exclusively on training rows. Missing JPEG/face
    # measurements stay distinct from measured zeros in the source report.
    estimator = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), estimator)
    estimator.fit(matrix, labels)
    return FittedFusionModel(model_type, names, estimator)


def select_fusion_model(
    split: DatasetSplit,
    features_by_path: Mapping[str, Mapping[str, float | None]],
    feature_names: Sequence[str],
    *,
    candidates: Sequence[str] = ("logistic_regression", "random_forest"),
    seed: int = 42,
) -> FusionSelection:
    """Choose a model and threshold on validation data; never inspect test data."""

    if not split.train or not split.validation:
        raise ValueError("fusion selection requires train and validation splits")

    fitted = []
    reports = []
    for model_type in candidates:
        model = fit_fusion_model(
            split.train, features_by_path, feature_names, model_type=model_type, seed=seed
        )
        scores = predict_fake_scores(model, split.validation, features_by_path)
        labels = [record.label or "" for record in split.validation]
        threshold, metrics = select_threshold(labels, scores)
        fitted.append((model, threshold))
        reports.append(FusionCandidate(model_type, threshold, metrics))

    best_index = max(
        range(len(reports)),
        key=lambda index: (reports[index].validation.f1, reports[index].validation.roc_auc or -1),
    )
    model, threshold = fitted[best_index]
    return FusionSelection(model, threshold, tuple(reports))


def predict_fake_scores(
    model: FittedFusionModel,
    records,
    features_by_path: Mapping[str, Mapping[str, float | None]],
) -> tuple[float, ...]:
    """Return the fusion model's fake-class probabilities for supplied records."""

    matrix, _ = _matrix(records, features_by_path, model.feature_names)
    classes = list(model.estimator.classes_)
    if "fake" not in classes:
        raise ValueError("fusion model has no fake class")
    fake_index = classes.index("fake")
    return tuple(float(row[fake_index]) for row in model.estimator.predict_proba(matrix))


def evaluate_fusion_model(
    model: FittedFusionModel,
    records,
    features_by_path: Mapping[str, Mapping[str, float | None]],
    *,
    threshold: float,
) -> FusionEvaluation:
    """Evaluate one already-fitted model; callers should use held-out test records."""

    labels = [record.label or "" for record in records]
    started = perf_counter()
    scores = predict_fake_scores(model, records, features_by_path)
    elapsed = (perf_counter() - started) * 1000
    predictions = ["fake" if score >= threshold else "real" for score in scores]
    per_sample = elapsed / len(scores) if scores else 0.0
    return FusionEvaluation(
        metrics=evaluate_binary_classification(labels, predictions, scores=scores),
        latency=LatencySummary((per_sample,), per_sample, per_sample, per_sample, per_sample),
        samples=len(scores),
    )


def evaluate_score_map(records, scores_by_path: Mapping[str, float], *, threshold: float) -> FusionEvaluation:
    """Evaluate existing classifier or handcrafted-fusion scores with the same metrics."""

    labels = [record.label or "" for record in records]
    scores = tuple(float(scores_by_path[record.path]) for record in records)
    predictions = ["fake" if score >= threshold else "real" for score in scores]
    zero = LatencySummary((0.0,), 0.0, 0.0, 0.0, 0.0)
    return FusionEvaluation(
        metrics=evaluate_binary_classification(labels, predictions, scores=scores),
        latency=zero,
        samples=len(scores),
    )


def select_threshold(labels: Sequence[str], scores: Sequence[float]) -> tuple[float, BinaryEvaluation]:
    """Select an F1-optimal threshold only from validation labels and scores."""

    options = []
    for index in range(1, 20):
        threshold = index / 20
        predictions = ["fake" if score >= threshold else "real" for score in scores]
        options.append((threshold, evaluate_binary_classification(labels, predictions, scores=scores)))
    return max(options, key=lambda item: (item[1].f1, item[1].recall, -item[0]))


def save_fusion_artifact(selection: FusionSelection, path: str | Path) -> Path:
    """Save a selected evaluation artifact outside production model paths."""

    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": selection.selected.estimator,
            "model_type": selection.selected.model_type,
            "feature_names": selection.selected.feature_names,
            "threshold": selection.selected_threshold,
            "validation_candidates": [asdict(item) for item in selection.candidates],
        },
        destination,
    )
    return destination


def _matrix(records, features_by_path, feature_names):
    matrix, labels = [], []
    for record in records:
        try:
            row = features_by_path[record.path]
            matrix.append([float(row[name]) if row[name] is not None else float("nan") for name in feature_names])
        except KeyError as error:
            raise ValueError(f"missing fusion feature for {record.path}: {error.args[0]}") from error
        if record.label not in {"real", "fake"}:
            raise ValueError("fusion records require reviewed real/fake labels")
        labels.append(record.label)
    if not matrix:
        raise ValueError("fusion requires records")
    return matrix, labels
