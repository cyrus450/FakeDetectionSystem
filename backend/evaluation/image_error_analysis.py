"""Offline error analysis for reviewed Image V2 benchmark results."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

from .manifest import DatasetRecord


@dataclass(frozen=True)
class ErrorSample:
    """One scored benchmark sample retained for offline review."""

    path: str
    label: str
    prediction: str
    fake_score: float
    generator_family: str | None
    transformations: tuple[str, ...]
    face_category: str


@dataclass(frozen=True)
class ErrorBreakdown:
    """Error counts for a reviewed subset; no metric is inferred."""

    samples: int
    false_positives: int
    false_negatives: int


@dataclass(frozen=True)
class ImageErrorAnalysis:
    """Break down evaluated classifier errors for manual investigation."""

    false_positives: tuple[ErrorSample, ...]
    false_negatives: tuple[ErrorSample, ...]
    low_confidence: tuple[ErrorSample, ...]
    by_generator: Mapping[str, ErrorBreakdown]
    by_transformation: Mapping[str, ErrorBreakdown]
    by_face_category: Mapping[str, ErrorBreakdown]


def analyze_image_errors(
    records: Sequence[DatasetRecord],
    scores_by_path: Mapping[str, float],
    *,
    threshold: float,
    low_confidence_margin: float,
    features_by_path: Mapping[str, Mapping[str, float]] | None = None,
) -> ImageErrorAnalysis:
    """Analyze scores from one fixed split without fitting or selecting a model.

    ``low_confidence_margin`` is explicit because the definition of a
    borderline case belongs to an experiment report, not production inference.
    """

    if not 0 < threshold < 1:
        raise ValueError("threshold must be between zero and one")
    if not 0 <= low_confidence_margin < 1:
        raise ValueError("low_confidence_margin must be within [0, 1)")
    if not records:
        raise ValueError("error analysis requires reviewed image records")

    samples = tuple(
        _sample(record, scores_by_path, threshold, features_by_path) for record in records
    )
    false_positives = tuple(
        sample for sample in samples if sample.label == "real" and sample.prediction == "fake"
    )
    false_negatives = tuple(
        sample for sample in samples if sample.label == "fake" and sample.prediction == "real"
    )
    low_confidence = tuple(
        sample for sample in samples if abs(sample.fake_score - threshold) <= low_confidence_margin
    )
    return ImageErrorAnalysis(
        false_positives=false_positives,
        false_negatives=false_negatives,
        low_confidence=low_confidence,
        by_generator=_breakdown(samples, lambda sample: sample.generator_family or "unknown"),
        by_transformation=_transformation_breakdown(samples),
        by_face_category=_breakdown(samples, lambda sample: sample.face_category),
    )


def _sample(record, scores_by_path, threshold, features_by_path):
    if record.modality != "image" or record.label not in {"real", "fake"}:
        raise ValueError("error analysis requires reviewed real/fake image records")
    try:
        score = float(scores_by_path[record.path])
    except KeyError as error:
        raise ValueError(f"missing score for {record.path}") from error
    if not 0 <= score <= 1:
        raise ValueError("fake scores must be within [0, 1]")
    features = (features_by_path or {}).get(record.path, {})
    face_count = features.get("faces_detected")
    face_category = "unknown" if face_count is None else ("face" if float(face_count) > 0 else "non_face")
    return ErrorSample(
        path=record.path,
        label=record.label,
        prediction="fake" if score >= threshold else "real",
        fake_score=score,
        generator_family=record.generator_family,
        transformations=record.transformations,
        face_category=face_category,
    )


def _breakdown(samples, key_for_sample):
    groups: dict[str, list[ErrorSample]] = {}
    for sample in samples:
        groups.setdefault(key_for_sample(sample), []).append(sample)
    return {key: _counts(group) for key, group in sorted(groups.items())}


def _transformation_breakdown(samples):
    groups: dict[str, list[ErrorSample]] = {}
    for sample in samples:
        for transformation in sample.transformations or ("none",):
            groups.setdefault(transformation, []).append(sample)
    return {key: _counts(group) for key, group in sorted(groups.items())}


def _counts(samples):
    return ErrorBreakdown(
        samples=len(samples),
        false_positives=sum(sample.label == "real" and sample.prediction == "fake" for sample in samples),
        false_negatives=sum(sample.label == "fake" and sample.prediction == "real" for sample in samples),
    )
