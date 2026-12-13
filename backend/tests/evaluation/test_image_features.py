import unittest

from backend.evaluation.image_features import features_from_image_report, selected_features


class ImageFeatureTests(unittest.TestCase):
    def test_unavailable_signals_are_distinct_from_zero(self):
        report = {
            "ai_detector": {"prediction": "fake", "confidence": 0.7},
            "ela": {"max_difference": 0},
            "jpeg": {"jpeg_artifact_score": None, "status": "not_applicable"},
            "noise": {"mean_noise": 0, "std_noise": 0, "high_noise_ratio": 0},
            "face_analysis": {"faces_detected": None, "faces": []},
        }
        values = features_from_image_report(report)
        self.assertIsNone(values["jpeg_artifact_score"])
        self.assertIsNone(values["faces_detected"])
        self.assertIsNone(values["face_blur_mean"])
        self.assertEqual(values["noise_mean"], 0)
        report["face_analysis"]["faces_detected"] = 0
        self.assertEqual(features_from_image_report(report)["faces_detected"], 0)

    def test_extracts_existing_pipeline_signals(self):
        report = {
            "ai_detector": {"prediction": "real", "confidence": 0.8},
            "ela": {"max_difference": 3},
            "jpeg": {"jpeg_artifact_score": 4, "vertical_block_score": 5, "horizontal_block_score": 6},
            "noise": {"mean_noise": 1, "std_noise": 2, "high_noise_ratio": 0.1},
            "face_analysis": {
                "faces_detected": 1,
                "faces": [{"quality": {"blur": 2, "brightness": 3, "contrast": 4, "sharpness": 5}, "geometry": {"aspect_ratio": 1.5}}],
            },
        }

        features = features_from_image_report(report)

        self.assertAlmostEqual(features["classifier_fake_score"], 0.2)
        self.assertEqual(features["face_aspect_ratio_mean"], 1.5)
        self.assertEqual(selected_features(("classifier", "ela")), ("classifier_fake_score", "ela_max_difference"))


if __name__ == "__main__":
    unittest.main()
