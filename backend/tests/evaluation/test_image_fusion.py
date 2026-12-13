import tempfile
import unittest
from pathlib import Path

from backend.evaluation.image_fusion import (
    evaluate_fusion_model,
    evaluate_score_map,
    fit_fusion_model,
    predict_fake_scores,
    save_fusion_artifact,
    select_fusion_model,
)
from backend.evaluation.manifest import DatasetRecord
from backend.evaluation.splits import DatasetSplit


def record(path, label):
    return DatasetRecord(path, "image", label, group_id=path)


class ImageFusionTests(unittest.TestCase):
    def test_optional_features_use_only_training_medians(self):
        rows = (record("a", "real"), record("b", "fake"), record("c", "real"))
        features = {"a": {"jpeg": 3, "face": None}, "b": {"jpeg": None, "face": None},
                    "c": {"jpeg": 80, "face": 1}}
        model = fit_fusion_model(rows[:2], features, ("jpeg", "face"))
        self.assertEqual(model.estimator[0].statistics_[0], 3)
        self.assertEqual(len(predict_fake_scores(model, rows, features)), 3)

    def test_selects_on_validation_and_evaluates_held_out_test(self):
        train = tuple(record(f"train-{label}-{index}", label) for label in ("real", "fake") for index in range(4))
        validation = tuple(record(f"validation-{label}-{index}", label) for label in ("real", "fake") for index in range(2))
        test = tuple(record(f"test-{label}-{index}", label) for label in ("real", "fake") for index in range(2))
        split = DatasetSplit(train, validation, test)
        features = {
            item.path: {"classifier_fake_score": 0.1 if item.label == "real" else 0.9, "ela_max_difference": 1 if item.label == "real" else 5}
            for item in train + validation + test
        }

        selection = select_fusion_model(split, features, ("classifier_fake_score", "ela_max_difference"))
        held_out = evaluate_fusion_model(selection.selected, test, features, threshold=selection.selected_threshold)

        self.assertEqual(len(selection.candidates), 2)
        self.assertEqual(held_out.metrics.accuracy, 1.0)
        with tempfile.TemporaryDirectory() as directory:
            self.assertTrue(save_fusion_artifact(selection, Path(directory) / "fusion.joblib").is_file())

    def test_score_map_compares_handcrafted_scores_with_shared_metrics(self):
        records = (record("one", "real"), record("two", "fake"))
        result = evaluate_score_map(records, {"one": 0.1, "two": 0.9}, threshold=0.5)

        self.assertEqual(result.metrics.accuracy, 1.0)


if __name__ == "__main__":
    unittest.main()
