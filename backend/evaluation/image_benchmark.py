"""Validation and leakage checks for reviewed image benchmarks."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .manifest import DatasetRecord, sha256_file
from .splits import DatasetSplit, split_records


IMAGE_LABELS = {"real", "fake"}


def validate_image_manifest(
    records: Iterable[DatasetRecord],
    *,
    verify_hashes: bool = True,
) -> tuple[DatasetRecord, ...]:
    """Validate reviewed image records without assigning any missing metadata."""

    samples = tuple(records)
    if not samples:
        raise ValueError("image benchmark manifest cannot be empty")

    hash_groups: dict[str, str] = {}
    for record in samples:
        if record.modality != "image":
            raise ValueError("image benchmark contains a non-image record")
        if record.label not in IMAGE_LABELS:
            raise ValueError("image benchmark labels must be real or fake")
        if not record.group_id or not record.sha256:
            raise ValueError("image benchmark records require group_id and sha256")

        sample_path = Path(record.path)
        if not sample_path.is_file():
            raise FileNotFoundError(sample_path)
        if verify_hashes and sha256_file(sample_path) != record.sha256:
            raise ValueError(f"sha256 does not match file: {sample_path}")

        previous_group = hash_groups.setdefault(record.sha256, record.group_id)
        if previous_group != record.group_id:
            raise ValueError("identical hashes must share one leakage-control group")

    return samples


def create_image_split(
    records: Iterable[DatasetRecord],
    *,
    validation_size: float = 0.10,
    test_size: float = 0.20,
    seed: int = 42,
) -> DatasetSplit:
    """Validate then create a deterministic leakage-safe image split."""

    split = split_records(
        validate_image_manifest(records),
        validation_size=validation_size,
        test_size=test_size,
        seed=seed,
    )
    validate_image_split(split)
    return split


def validate_image_split(split: DatasetSplit) -> None:
    """Reject duplicated groups or hashes across train/validation/test splits."""

    by_name = {
        "train": split.train,
        "validation": split.validation,
        "test": split.test,
    }
    validate_image_manifest(
        record for records in by_name.values() for record in records
    )

    group_splits: dict[str, str] = {}
    hash_splits: dict[str, str] = {}
    for split_name, records in by_name.items():
        for record in records:
            _ensure_single_split(group_splits, record.group_id, split_name, "group")
            _ensure_single_split(hash_splits, record.sha256, split_name, "hash")


def _ensure_single_split(
    seen: dict[str, str], key: str | None, split_name: str, label: str
) -> None:
    previous = seen.setdefault(key or "", split_name)
    if previous != split_name:
        raise ValueError(f"{label} leakage between {previous} and {split_name}")
