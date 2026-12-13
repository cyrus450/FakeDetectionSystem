import unittest

from backend.evaluation.image_error_analysis import analyze_image_errors
from backend.evaluation.manifest import DatasetRecord


class ImageErrorAnalysisTests(unittest.TestCase):
    def test_breaks_down_errors_by_metadata_and_face_presence(self):
        records = (
            DatasetRecord("real-face", "image", "real", generator_family="camera", transformations=("jpeg",)),
            DatasetRecord("fake-non-face", "image", "fake", generator_family="sdxl", transformations=("resize",)),
            DatasetRecord("real-clean", "image", "real", transformations=()),
        )
        analysis = analyze_image_errors(
            records,
            {"real-face": 0.8, "fake-non-face": 0.2, "real-clean": 0.49},
            threshold=0.5,
            low_confidence_margin=0.02,
            features_by_path={
                "real-face": {"faces_detected": 1},
                "fake-non-face": {"faces_detected": 0},
            },
        )

        self.assertEqual(len(analysis.false_positives), 1)
        self.assertEqual(len(analysis.false_negatives), 1)
        self.assertEqual([sample.path for sample in analysis.low_confidence], ["real-clean"])
        self.assertEqual(analysis.by_generator["camera"].false_positives, 1)
        self.assertEqual(analysis.by_transformation["resize"].false_negatives, 1)
        self.assertEqual(analysis.by_face_category["face"].samples, 1)
        self.assertEqual(analysis.by_face_category["unknown"].samples, 1)

    def test_rejects_missing_scores_and_unreviewed_labels(self):
        record = DatasetRecord("sample", "image", "real")
        with self.assertRaisesRegex(ValueError, "missing score"):
            analyze_image_errors((record,), {}, threshold=0.5, low_confidence_margin=0.1)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            analyze_image_errors(
                (DatasetRecord("sample", "image", None),),
                {"sample": 0.5},
                threshold=0.5,
                low_confidence_margin=0.1,
            )


if __name__ == "__main__":
    unittest.main()
