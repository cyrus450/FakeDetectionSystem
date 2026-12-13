from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

import numpy as np
import torch

from backend.ai.image.specialists import Specialist, pooled_features
from backend.evaluation.manifest import DatasetRecord
from backend.evaluation.specialist_data import portrait_partitions
from backend.evaluation.train_specialists import fit, selection_key


class SpecialistTests(unittest.TestCase):
    def test_pair_isolation_and_order_independence(self):
        rows = []
        for category in ("real", "swap", "fake"):
            for i in range(128):
                stem = i + (1000 if category == "fake" else 0)
                name = f"{category}/images/{stem}.png"
                rows.append(DatasetRecord(name, "image", "real" if category == "real" else "fake",
                    source="doi:10.5281/zenodo.22086398", group_id=f"segdeep-{stem}",
                    metadata={"category": category, "source_path": name}))
        split = portrait_partitions([], rows)
        shuffled = portrait_partitions([], list(reversed(rows)))
        def groups(partitions):
            return [{r.group_id for r in part} for part in
                    (partitions.train, partitions.validation, partitions.test)]
        a, b, c = groups(split)
        self.assertEqual(groups(split), groups(shuffled))
        self.assertEqual((len(a), len(b), len(c)), (64, 64, 128))
        self.assertFalse(a & b or b & c or c & a)
        with self.assertRaises(ValueError):
            portrait_partitions([], rows[:-1])
        with self.assertRaises(ValueError):
            portrait_partitions([], [replace(rows[0], label="fake")] + rows[1:])

    def test_export_matches_fitted_predictions_and_rejects_wrong_checkpoint(self):
        matrix = np.random.default_rng(2).normal(size=(16, 1536))
        labels = np.tile([0, 1], 8)
        model = fit("generation", 6, 0.01, "fixture", matrix, labels)
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            model.save(directory)
            loaded = Specialist.load("generation", "fixture", directory)
            np.testing.assert_allclose(loaded.scores(matrix), model.scores(matrix))
            with self.assertRaises(ValueError):
                Specialist.load("generation", "other", directory)
            with self.assertRaises(ValueError):
                loaded.scores(np.full((2, 1536), np.nan))

    def test_patch_statistics_and_validation_selection(self):
        batch = torch.ones(2, 196, 768)
        features = pooled_features([batch] * 4, 3)
        self.assertEqual(features.shape, (2, 1536))
        np.testing.assert_array_equal(features[:, :768], 1)
        np.testing.assert_array_equal(features[:, 768:], 0)
        def conditions(a, b):
            return [{"balanced_accuracy": x, "roc_auc": x} for x in (a, b)]
        self.assertGreater(selection_key(conditions(0.65, 0.65)), selection_key(conditions(1, 0.5)))
