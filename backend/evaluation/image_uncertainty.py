"""Validation-derived uncertainty policies for offline Image V2 experiments."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .metrics import BinaryEvaluation, evaluate_binary_classification


@dataclass(frozen=True)
class UncertaintyPolicy:
    """A score interval withheld as ``UNCERTAIN`` by an offline experiment."""

    real_max_score: float
    fake_min_score: float
    validation_selective_accuracy: float
    validation_coverage: float
    selection_method: str = "maximize_validation_selective_accuracy_then_coverage"


@dataclass(frozen=True)
class UncertaintyEvaluation:
    """Held-out evaluation of a fixed policy, including withheld cases."""

    decisions: tuple[str, ...]
    uncertain_samples: int
    coverage: float
    selective_metrics: BinaryEvaluation | None


def select_uncertainty_policy(
    validation_labels: Sequence[str],
    validation_scores: Sequence[float],
    *,
    threshold: float,
) -> UncertaintyPolicy:
    """Choose an uncertainty interval from validation data only.

    Every interval encloses the already selected decision threshold. Candidates
    are observed validation scores, so no arbitrary production margin is used.
    Candidates maximize accuracy on non-withheld decisions; tied candidates
    retain more validation samples. The returned policy must be evaluated on a
    separate held-out split before any production consideration.
    """

    labels, scores = _validated_labels_scores(validation_labels, validation_scores)
    if not 0 < threshold < 1:
        raise ValueError("threshold must be between zero and one")
    lower_candidates = sorted({0.0, *(score for score in scores if score < threshold)})
    upper_candidates = sorted({1.0, *(score for score in scores if score >= threshold)})
    candidates = []
    for lower in lower_candidates:
        for upper in upper_candidates:
            evaluation = evaluate_uncertainty_policy(
                labels, scores, UncertaintyPolicy(lower, upper, 0.0, 0.0)
            )
            if evaluation.selective_metrics is None:
                continue
            candidates.append((evaluation, lower, upper))
    if not candidates:
        raise ValueError("validation data cannot produce a non-empty decisive set")
    evaluation, lower, upper = max(
        candidates,
        key=lambda item: (
            item[0].selective_metrics.accuracy if item[0].selective_metrics else -1,
            item[0].coverage,
            -(item[2] - item[1]),
        ),
    )
    return UncertaintyPolicy(
        real_max_score=lower,
        fake_min_score=upper,
        validation_selective_accuracy=evaluation.selective_metrics.accuracy,
        validation_coverage=evaluation.coverage,
    )


def evaluate_uncertainty_policy(
    labels: Sequence[str], scores: Sequence[float], policy: UncertaintyPolicy
) -> UncertaintyEvaluation:
    """Evaluate a fixed policy without fitting or changing it."""

    checked_labels, checked_scores = _validated_labels_scores(labels, scores)
    if not 0 <= policy.real_max_score < policy.fake_min_score <= 1:
        raise ValueError("uncertainty policy requires ordered score bounds")
    decisions = tuple(
        "REAL" if score <= policy.real_max_score else "AI-GENERATED" if score >= policy.fake_min_score else "UNCERTAIN"
        for score in checked_scores
    )
    selected = [
        (label, score, decision)
        for label, score, decision in zip(checked_labels, checked_scores, decisions)
        if decision != "UNCERTAIN"
    ]
    metrics = None
    if selected:
        metrics = evaluate_binary_classification(
            [label for label, _, _ in selected],
            ["real" if decision == "REAL" else "fake" for _, _, decision in selected],
            scores=[score for _, score, _ in selected],
        )
    uncertain = len(checked_labels) - len(selected)
    return UncertaintyEvaluation(
        decisions=decisions,
        uncertain_samples=uncertain,
        coverage=len(selected) / len(checked_labels),
        selective_metrics=metrics,
    )


def _validated_labels_scores(labels, scores):
    labels = tuple(labels)
    scores = tuple(float(score) for score in scores)
    if not labels or len(labels) != len(scores):
        raise ValueError("labels and scores must be non-empty and equally sized")
    if set(labels) - {"real", "fake"}:
        raise ValueError("uncertainty labels must be real or fake")
    if any(score < 0 or score > 1 for score in scores):
        raise ValueError("uncertainty scores must be within [0, 1]")
    return labels, scores
