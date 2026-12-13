import unittest

from backend.evaluation.image_uncertainty import (
    UncertaintyPolicy,
    evaluate_uncertainty_policy,
    select_uncertainty_policy,
)


class ImageUncertaintyTests(unittest.TestCase):
    def test_selects_from_validation_then_evaluates_fixed_policy(self):
        policy = select_uncertainty_policy(
            ["real", "real", "fake", "fake"],
            [0.1, 0.45, 0.55, 0.9],
            threshold=0.5,
        )
        result = evaluate_uncertainty_policy(
            ["real", "fake", "real"], [0.1, 0.9, 0.5], policy
        )

        self.assertLess(policy.real_max_score, policy.fake_min_score)
        self.assertGreater(policy.validation_coverage, 0)
        self.assertEqual(result.decisions[0], "REAL")
        self.assertEqual(result.decisions[1], "AI-GENERATED")
        self.assertIn(result.decisions[2], {"REAL", "AI-GENERATED", "UNCERTAIN"})
        self.assertIsNotNone(result.selective_metrics)

    def test_rejects_invalid_policy_and_scores(self):
        with self.assertRaisesRegex(ValueError, "ordered"):
            evaluate_uncertainty_policy(
                ["real"], [0.2], UncertaintyPolicy(0.7, 0.6, 0, 0)
            )
        with self.assertRaisesRegex(ValueError, "within"):
            select_uncertainty_policy(["real"], [1.1], threshold=0.5)


if __name__ == "__main__":
    unittest.main()
