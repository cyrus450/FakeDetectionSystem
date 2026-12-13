import tempfile
import unittest
from pathlib import Path

from backend.evaluation.image_calibration import (
    calibrate_scores,
    evaluate_calibrated_scores,
    save_calibration_artifact,
    select_calibrator,
)


class ImageCalibrationTests(unittest.TestCase):
    def test_selects_on_validation_and_evaluates_separate_scores(self):
        selection = select_calibrator(
            ["real", "real", "real", "fake", "fake", "fake"],
            [0.1, 0.2, 0.4, 0.6, 0.8, 0.9],
        )
        test_scores = calibrate_scores(selection.selected, [0.15, 0.85])
        evaluation = evaluate_calibrated_scores(
            ["real", "fake"], test_scores, threshold=selection.selected_threshold
        )

        self.assertEqual(len(selection.candidates), 2)
        self.assertEqual(evaluation.samples, 2)
        self.assertGreaterEqual(evaluation.expected_calibration_error, 0.0)
        with tempfile.TemporaryDirectory() as directory:
            self.assertTrue(save_calibration_artifact(selection, Path(directory) / "calibration.joblib").is_file())

    def test_rejects_test_like_single_class_validation_data(self):
        with self.assertRaisesRegex(ValueError, "both real and fake"):
            select_calibrator(["fake", "fake"], [0.7, 0.8])


if __name__ == "__main__":
    unittest.main()
