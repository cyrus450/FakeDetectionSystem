"""Regression tests for the deployed decision policy without downloading any models."""

import json
import unittest
from pathlib import Path

from PIL import Image

from backend.ai.image.origin.capture import camera_hints, sensor_readings, xmp_fields
from backend.ai.image.origin.policy import assess, policy, sigmoid
from backend.ai.image.origin.v3 import interpret
from backend.services.image_review import Correction


def signals(**changes):
    return {
        **dict(
            heights=[],
            swin=0.12,
            guard=0.07,
            tile_mean=0.26,
            features=[0.0] * 22,
            reference=0.12,
            generation=0.1,
        ),
        **changes,
    }


def report(tags=None, signed=None):
    return dict(
        visual_analysis=dict(source={}, generation_score=0.04, portrait_score=None),
        decision=dict(
            prediction="Fake" if signed else "Real",
            review_below=0.75,
            visual_prediction="Real",
            review_reasons=[],
        ),
        origin=dict(kind=signed, tags=tags or {}),
    )


class VisionTests(unittest.TestCase):
    def test_nonnegative_generation_inputs(self):
        cfg = policy()
        self.assertEqual(cfg["version"], "3.0")
        self.assertGreaterEqual(min(cfg["model"]["weights"]), 0)
        for key in set(cfg["keys"]) - {"forensic"}:
            scores = [
                assess(signals(**{key: v}), cfg)["generation_score"] for v in (0.01, 0.1, 0.4, 0.8, 0.99)
            ]
            self.assertEqual(scores, sorted(scores))

    def test_abstention_policy(self):
        from unittest.mock import patch

        from backend.ai.image.origin.v3 import combine

        cfg = {**policy(), "isotonic": None, "corroboration_limit": 0.12}
        r = signals(forensic=0.1)
        with patch(
            "backend.ai.image.origin.policy.assess", return_value={"score": 0.67, "flags": ["uncertain"]}
        ):
            self.assertFalse(combine(r, cfg, 0.08, [])["flags"])
            self.assertTrue(combine(r, cfg, 0.2, [])["flags"])
        with patch("backend.ai.image.origin.policy.assess", return_value={"score": 0.92, "flags": []}):
            self.assertTrue(combine(r, cfg, 0.08, [])["flags"])

    def test_reconstruct_and_separate(self):
        v = assess(signals(heights=[0.42], portrait=0.7), policy())
        self.assertAlmostEqual(
            sigmoid(v["intercept"] + sum(t["contribution"] for t in v["terms"])), v["uncalibrated"]
        )
        g = v["generation_score"]
        self.assertAlmostEqual(v["score"], g + (1 - g) * v["portrait_score"])
        many = assess(signals(heights=[0.29, 0.25], portrait=0.98), policy())
        self.assertIsNone(many["portrait_score"])
        self.assertAlmostEqual(many["score"], g)

    def test_verified_declarations_take_precedence(self):
        r = report({"Camera": "iPhone", "Editor": "Photoshop"}, "generated")
        interpret(r)
        self.assertEqual(r["decision"]["category"], "generated")
        r = report(signed="edited")
        r["origin"]["composite"] = True
        interpret(r)
        self.assertEqual(r["decision"]["category"], "partial")

    def test_unsigned_tags_can_request_review_only(self):
        r = report({"XMP source hint": "trainedAlgorithmicMedia"})
        interpret(r)
        self.assertEqual(r["decision"]["prediction"], "Inconclusive")
        r = report({"Editing credit": "Apple Photos Clean Up"})
        interpret(r)
        self.assertEqual(r["decision"]["category"], "ai_edited")
        self.assertEqual(r["decision"]["prediction"], "Real")
        r = report({"Camera": "iPhone 16 Pro Max"})
        r["decision"]["prediction"] = "Inconclusive"
        interpret(r)
        self.assertEqual(r["decision"]["prediction"], "Inconclusive")

    def test_metadata_minimization_and_safe_parsing(self):
        self.assertEqual(xmp_fields(b'<!DOCTYPE d [<!ENTITY a "x">]><d>&a;</d>'), {})
        self.assertEqual(xmp_fields(b"x" * 300000), {})
        im = Image.new("RGB", (130, 80))
        im.info["xmp"] = (
            b'<p Credit="Apple Photos Clean Up" GPS="private" Serial="private" Prompt="private"/>'
        )
        tags = {}
        camera_hints(im, im.getexif(), tags)
        self.assertEqual(tags["Editing credit"], "Apple Photos Clean Up")
        self.assertNotIn("private", str(tags))
        self.assertEqual(len(sensor_readings(im)), 3)
        self.assertNotIn("nan", str(sensor_readings(im)))
        self.assertFalse(sensor_readings(Image.new("RGB", (16, 16))))

    def test_matching_public_measurements(self):
        data = json.loads((Path(__file__).parents[2] / "reports/image/v3.json").read_text())
        self.assertEqual(data["policy"], policy())
        candidates = [r for r in data["selection"] if r["automatic_eligible"]]
        self.assertEqual(min(candidates, key=lambda r: r["macro_brier"])["name"], policy()["selected"])
        for b in data["benchmarks"]:
            self.assertEqual(b["correct"] + b["misses"] + b["false_flags"] + b["reviews"], b["n"])
            self.assertEqual(sum(b["counts"].values()), b["n"])
            self.assertLessEqual(b["ece"], 1.0)
        for dataset in data["comparisons"].values():
            for row in dataset.values():
                self.assertEqual(sum(row["counts"].values()), row["n"])

    def test_feedback_taxonomy(self):
        for key in [
            "photograph",
            "conventional",
            "partial",
            "ai_edited",
            "generated",
            "facial_edit",
            "unsure",
        ]:
            self.assertEqual(Correction(label=key).label, key)
