import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from backend.evaluation.image_benchmark import (
    create_image_split,
    validate_image_manifest,
    validate_image_split,
)
from backend.evaluation.manifest import build_record
from backend.evaluation.splits import DatasetSplit


class ImageBenchmarkTests(unittest.TestCase):
    def _records(self, directory: Path):
        records = []
        for label in ("real", "fake"):
            for index in range(4):
                path = directory / f"{label}-{index}.jpg"
                path.write_bytes(f"{label}-{index}".encode())
                records.append(build_record(path, modality="image", label=label))
        return records

    def test_split_is_deterministic_and_has_no_hash_or_group_leakage(self):
        with tempfile.TemporaryDirectory() as directory:
            records = self._records(Path(directory))
            first = create_image_split(records, validation_size=0.25, test_size=0.25, seed=9)
            second = create_image_split(records, validation_size=0.25, test_size=0.25, seed=9)

            self.assertEqual(first, second)
            split_groups = [
                {record.group_id for record in samples}
                for samples in (first.train, first.validation, first.test)
            ]
            self.assertFalse(split_groups[0] & split_groups[1])
            self.assertFalse(split_groups[0] & split_groups[2])
            self.assertFalse(split_groups[1] & split_groups[2])

    def test_rejects_invalid_labels_missing_files_and_hash_group_conflicts(self):
        with tempfile.TemporaryDirectory() as directory:
            records = self._records(Path(directory))
            with self.assertRaisesRegex(ValueError, "labels"):
                validate_image_manifest([replace(records[0], label="unknown")])
            with self.assertRaises(FileNotFoundError):
                validate_image_manifest([replace(records[0], path=str(Path(directory) / "missing.jpg"))])
            with self.assertRaisesRegex(ValueError, "leakage-control group"):
                validate_image_manifest([records[0], replace(records[0], group_id="other")])

    def test_rejects_groups_or_hashes_crossing_split_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            record = self._records(Path(directory))[0]
            split = DatasetSplit((record,), (record,), ())

            with self.assertRaisesRegex(ValueError, "group leakage"):
                validate_image_split(split)


if __name__ == "__main__":
    unittest.main()
