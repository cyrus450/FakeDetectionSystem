import tempfile
import unittest
from pathlib import Path

from backend.evaluation.image_ablation import AblationSpec, run_validation_ablations, write_ablation_results
from backend.evaluation.manifest import DatasetRecord
from backend.evaluation.splits import DatasetSplit


class ImageAblationTests(unittest.TestCase):
    def test_runs_validation_only_and_writes_machine_readable_results(self):
        train = (
            DatasetRecord("train-real", "image", "real", group_id="tr"),
            DatasetRecord("train-fake", "image", "fake", group_id="tf"),
        )
        validation = (
            DatasetRecord("valid-real", "image", "real", group_id="vr"),
            DatasetRecord("valid-fake", "image", "fake", group_id="vf"),
        )
        split = DatasetSplit(train, validation, ())
        features = {
            "train-real": {"classifier_fake_score": 0.1, "ela_max_difference": 1},
            "train-fake": {"classifier_fake_score": 0.9, "ela_max_difference": 2},
            "valid-real": {"classifier_fake_score": 0.2, "ela_max_difference": 1},
            "valid-fake": {"classifier_fake_score": 0.8, "ela_max_difference": 2},
        }

        def factory(names, _features, _labels):
            return lambda row: row[names[0]]

        results = run_validation_ablations(
            split,
            features,
            factory,
            specs=(AblationSpec("baseline", ("classifier",)),),
        )

        self.assertEqual(results[0].metrics.accuracy, 1.0)
        self.assertEqual(results[0].samples, 2)
        with tempfile.TemporaryDirectory() as directory:
            output = write_ablation_results(results, Path(directory) / "results.json")
            self.assertIn('"baseline"', output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
