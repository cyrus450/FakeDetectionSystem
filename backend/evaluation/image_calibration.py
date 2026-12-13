"""Validation-fitted probability calibration for offline image experiments."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Sequence

import joblib
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss

from .image_fusion import select_threshold
from .metrics import BinaryEvaluation, evaluate_binary_classification


@dataclass
class ProbabilityCalibrator:
    method: str
    estimator: object


@dataclass(frozen=True)
class CalibrationCandidate:
    method: str
    threshold: float
    validation: BinaryEvaluation
    brier_score: float
    expected_calibration_error: float


@dataclass
class CalibrationSelection:
    selected: ProbabilityCalibrator
    selected_threshold: float
    candidates: tuple[CalibrationCandidate, ...]


@dataclass(frozen=True)
class CalibrationEvaluation:
    metrics: BinaryEvaluation
    brier_score: float
    expected_calibration_error: float
    threshold: float
    samples: int


def select_calibrator(
    validation_labels: Sequence[str],
    validation_scores: Sequence[float],
    *,
    methods: Sequence[str] = ("platt", "isotonic"),
    seed: int = 42,
) -> CalibrationSelection:
    """Fit and choose calibrators using validation scores only, never test scores."""

    labels, scores = _validated_labels_scores(validation_labels, validation_scores)
    if len(set(labels)) != 2:
        raise ValueError("calibration selection requires both real and fake validation labels")

    calibrators, candidates = [], []
    targets = [label == "fake" for label in labels]
    for method in methods:
        calibrator = _fit_calibrator(method, scores, targets, seed)
        calibrated = calibrate_scores(calibrator, scores)
        threshold, metrics = select_threshold(labels, calibrated)
        calibrators.append((calibrator, threshold))
        candidates.append(
            CalibrationCandidate(
                method=method,
                threshold=threshold,
                validation=metrics,
                brier_score=float(brier_score_loss(targets, calibrated)),
                expected_calibration_error=expected_calibration_error(labels, calibrated),
            )
        )

    selected_index = min(
        range(len(candidates)),
        key=lambda index: (
            candidates[index].brier_score,
            -candidates[index].validation.f1,
            candidates[index].expected_calibration_error,
        ),
    )
    calibrator, threshold = calibrators[selected_index]
    return CalibrationSelection(calibrator, threshold, tuple(candidates))


def calibrate_scores(calibrator: ProbabilityCalibrator, scores: Sequence[float]) -> tuple[float, ...]:
    """Apply an already fitted validation calibrator to scores from any split."""

    checked = _validate_scores(scores)
    if calibrator.method == "platt":
        calibrated = calibrator.estimator.predict_proba([[score] for score in checked])[:, 1]
    elif calibrator.method == "isotonic":
        calibrated = calibrator.estimator.predict(checked)
    else:
        raise ValueError("unknown calibrator method")
    return tuple(float(min(1.0, max(0.0, value))) for value in calibrated)


def evaluate_calibrated_scores(
    labels: Sequence[str], scores: Sequence[float], *, threshold: float
) -> CalibrationEvaluation:
    """Evaluate calibrated test scores without fitting or selecting anything."""

    checked_labels, checked_scores = _validated_labels_scores(labels, scores)
    predictions = ["fake" if score >= threshold else "real" for score in checked_scores]
    targets = [label == "fake" for label in checked_labels]
    return CalibrationEvaluation(
        metrics=evaluate_binary_classification(checked_labels, predictions, scores=checked_scores),
        brier_score=float(brier_score_loss(targets, checked_scores)),
        expected_calibration_error=expected_calibration_error(checked_labels, checked_scores),
        threshold=threshold,
        samples=len(checked_labels),
    )


def expected_calibration_error(
    labels: Sequence[str], scores: Sequence[float], *, bins: int = 10
) -> float:
    """Return standard equal-width expected calibration error for fake scores."""

    checked_labels, checked_scores = _validated_labels_scores(labels, scores)
    if bins < 1:
        raise ValueError("bins must be positive")
    total = len(checked_scores)
    error = 0.0
    for index in range(bins):
        lower, upper = index / bins, (index + 1) / bins
        members = [
            position
            for position, score in enumerate(checked_scores)
            if lower <= score < upper or (index == bins - 1 and score == 1.0)
        ]
        if not members:
            continue
        confidence = sum(checked_scores[position] for position in members) / len(members)
        observed = sum(checked_labels[position] == "fake" for position in members) / len(members)
        error += len(members) / total * abs(confidence - observed)
    return float(error)


def save_calibration_artifact(selection: CalibrationSelection, path: str | Path) -> Path:
    """Save an optional evaluation artifact outside production model paths."""

    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "method": selection.selected.method,
            "calibrator": selection.selected.estimator,
            "threshold": selection.selected_threshold,
            "validation_candidates": [asdict(candidate) for candidate in selection.candidates],
        },
        destination,
    )
    return destination


def _fit_calibrator(method, scores, targets, seed):
    if method == "platt":
        estimator = LogisticRegression(random_state=seed, max_iter=1000).fit(
            [[score] for score in scores], targets
        )
    elif method == "isotonic":
        estimator = IsotonicRegression(out_of_bounds="clip").fit(scores, targets)
    else:
        raise ValueError("method must be platt or isotonic")
    return ProbabilityCalibrator(method, estimator)


def _validated_labels_scores(labels, scores):
    labels = list(labels)
    scores = _validate_scores(scores)
    if not labels or len(labels) != len(scores):
        raise ValueError("labels and scores must be non-empty and equally sized")
    if set(labels) - {"real", "fake"}:
        raise ValueError("calibration labels must be real or fake")
    return labels, scores


def _validate_scores(scores):
    checked = tuple(float(score) for score in scores)
    if any(score < 0 or score > 1 for score in checked):
        raise ValueError("calibration scores must be within [0, 1]")
    return checked
