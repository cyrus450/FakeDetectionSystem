"""Feature adapters for signals already produced by the image pipeline."""

from __future__ import annotations

from statistics import mean
from typing import Mapping


FEATURE_GROUPS = {
    "classifier": ("classifier_fake_score",),
    "ela": ("ela_max_difference",),
    "jpeg": ("jpeg_artifact_score", "jpeg_vertical_block_score", "jpeg_horizontal_block_score"),
    "noise": ("noise_mean", "noise_std", "noise_high_ratio"),
    "face": (
        "faces_detected",
        "face_blur_mean",
        "face_brightness_mean",
        "face_contrast_mean",
        "face_sharpness_mean",
        "face_aspect_ratio_mean",
    ),
}


def features_from_image_report(report: Mapping[str, object]) -> dict[str, float | None]:
    """Convert an existing pipeline report into numeric evaluation features."""

    detector = _mapping(report, "ai_detector")
    prediction = str(detector.get("prediction", "")).lower()
    confidence = float(detector["confidence"])
    if prediction not in {"real", "fake"} or not 0 <= confidence <= 1:
        raise ValueError("image report has no valid classifier prediction/confidence")

    ela = _mapping(report, "ela")
    jpeg = _mapping(report, "jpeg")
    noise = _mapping(report, "noise")
    face = _mapping(report, "face_analysis")
    faces = face.get("faces", [])
    if not isinstance(faces, list):
        raise ValueError("face_analysis.faces must be a list")

    return {
        "classifier_fake_score": confidence if prediction == "fake" else 1.0 - confidence,
        "ela_max_difference": float(ela["max_difference"]),
        "jpeg_artifact_score": _optional_float(jpeg.get("jpeg_artifact_score")),
        "jpeg_vertical_block_score": _optional_float(jpeg.get("vertical_block_score")),
        "jpeg_horizontal_block_score": _optional_float(jpeg.get("horizontal_block_score")),
        "noise_mean": float(noise["mean_noise"]),
        "noise_std": float(noise["std_noise"]),
        "noise_high_ratio": float(noise["high_noise_ratio"]),
        "faces_detected": _optional_float(face.get("faces_detected")),
        "face_blur_mean": _face_mean(faces, "quality", "blur"),
        "face_brightness_mean": _face_mean(faces, "quality", "brightness"),
        "face_contrast_mean": _face_mean(faces, "quality", "contrast"),
        "face_sharpness_mean": _face_mean(faces, "quality", "sharpness"),
        "face_aspect_ratio_mean": _face_mean(faces, "geometry", "aspect_ratio"),
    }


def extract_existing_image_features(image_path: str) -> dict[str, float | None]:
    """Run the existing pipeline only when an offline experiment requests it."""

    from backend.ai.image.pipeline import image_pipeline

    return features_from_image_report(image_pipeline.analyze(image_path))


def selected_features(groups: tuple[str, ...]) -> tuple[str, ...]:
    """Return ordered, deduplicated features for declared existing signal groups."""

    names: list[str] = []
    for group in groups:
        if group not in FEATURE_GROUPS:
            raise ValueError(f"unknown image feature group: {group}")
        names.extend(FEATURE_GROUPS[group])
    return tuple(dict.fromkeys(names))


def _mapping(value: Mapping[str, object], key: str) -> Mapping[str, object]:
    nested = value.get(key)
    if not isinstance(nested, Mapping):
        raise ValueError(f"image report is missing {key}")
    return nested


def _optional_float(value):
    return float(value) if value is not None else None


def _face_mean(faces: list[object], section: str, key: str) -> float | None:
    values = []
    for face in faces:
        if not isinstance(face, Mapping):
            continue
        nested = face.get(section)
        if isinstance(nested, Mapping) and nested.get(key) is not None:
            values.append(float(nested[key]))
    return float(mean(values)) if values else None
