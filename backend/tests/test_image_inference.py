import unittest
from types import SimpleNamespace

import numpy as np
from PIL import Image

from backend.ai.image.inference import binary_labels, image_inference
from backend.ai.image.decision.scorer import image_scorer
from backend.ai.image.specialists import Specialist


class ImageModelTests(unittest.TestCase):
    def test_specialists_share_forward_and_preserve_scores(self):
        original = Image.new("RGB", (96, 96), "blue")
        baseline = image_inference.predict(original, attribution=True)
        heads = tuple(Specialist(task, 6, np.zeros(1536), 0, "test")
                      for task in ("generation", "portrait"))
        calls = []
        hook = image_inference.model.register_forward_hook(lambda *args: calls.append(1))
        try:
            result = image_inference.predict(original, attribution=True, specialists=heads)
        finally:
            hook.remove()
        self.assertEqual(calls, [1])
        self.assertNotIn("specialist_scores", baseline)
        self.assertEqual(result["specialist_scores"], {"generation": 0.5, "portrait": 0.5})
        for label, score in baseline["scores"].items():
            self.assertAlmostEqual(score, result["scores"][label], places=5)
        self.assertEqual(baseline["prediction"], result["prediction"])
        self.assertEqual(result["sensitivity_map"].size, (224, 224))

    def test_mapping_is_explicit(self):
        self.assertEqual(binary_labels(SimpleNamespace(id2label={0: "Human", 1: "AI"})), {0: "real", 1: "fake"})
        with self.assertRaises(ValueError):
            binary_labels(SimpleNamespace(id2label={0: "LABEL_0", 1: "LABEL_1"}))

    def test_single_forward_and_gradient(self):
        calls = []
        hook = image_inference.model.register_forward_hook(lambda *args: calls.append(1))
        try:
            result = image_inference.predict(Image.new("RGB", (80, 40)), attribution=True)
        finally:
            hook.remove()
        self.assertEqual(calls, [1])
        self.assertEqual(result["confidence"], max(result["scores"].values()))
        self.assertAlmostEqual(sum(result["scores"].values()), 1, places=6)
        self.assertEqual(result["prediction"], image_inference.labels[result["prediction_index"]])
        self.assertEqual(result["sensitivity_map"].size, (224, 224))
        self.assertEqual(result["device"], str(next(image_inference.model.parameters()).device))

    def test_review_policy_and_face_independence(self):
        for score, expected in [(0.59, "Inconclusive"), (0.6, "Fake"), (0.98, "Fake")]:
            for count in [None, 0, 4]:
                result = image_scorer.score({"face_analysis": {"faces_detected": count}, "ai_detector": {
                    "prediction": "fake", "confidence": score, "scores": {"fake": score, "real": 1-score}}})
                self.assertEqual(result["prediction"], expected)
                self.assertEqual(result["confidence"], score)

    def test_routed_decision_uses_only_fitted_head(self):
        generation, portrait = 0.02, 0.99
        face = {"quality": {"face_height": 120}}
        report = {"face_analysis": {"faces_detected": 1, "faces": [face], "coordinate_size": [500, 600]},
                  "ai_detector": {"model": "base", "scores": {"fake": .01, "real": .99}, "confidence": .99},
                  "specialists": {"scores": {"generation": generation, "portrait": portrait}}}
        decision = image_scorer.score(report)
        self.assertEqual((decision["task"], decision["prediction"]), ("portrait", "Fake"))
        self.assertAlmostEqual(decision["confidence"], decision["components"]["fake"])
        report["face_analysis"]["faces_detected"] = 2
        decision = image_scorer.score(report)
        self.assertEqual((decision["task"], decision["prediction"]), ("generation", "Real"))
        self.assertAlmostEqual(decision["confidence"], decision["components"]["real"])
        report["specialists"]["scores"].clear()
        self.assertTrue(image_scorer.score(report)["manual_review"])
