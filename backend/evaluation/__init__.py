"""Non-production utilities for reproducible detector evaluation."""

from .manifest import DatasetRecord, build_record, load_manifest, write_manifest
from .metrics import BinaryEvaluation, evaluate_binary_classification
from .image_baseline import ImageBaselineResult, evaluate_image_baseline
from .image_benchmark import create_image_split, validate_image_manifest, validate_image_split
from .image_fusion import evaluate_fusion_model, select_fusion_model
from .image_calibration import evaluate_calibrated_scores, select_calibrator
from .splits import DatasetSplit, split_records
from .timing import LatencySummary, measure_latency

__all__ = [
    "BinaryEvaluation",
    "DatasetRecord",
    "DatasetSplit",
    "ImageBaselineResult",
    "LatencySummary",
    "build_record",
    "evaluate_binary_classification",
    "evaluate_image_baseline",
    "evaluate_fusion_model",
    "evaluate_calibrated_scores",
    "create_image_split",
    "load_manifest",
    "measure_latency",
    "split_records",
    "select_fusion_model",
    "select_calibrator",
    "validate_image_manifest",
    "validate_image_split",
    "write_manifest",
]
