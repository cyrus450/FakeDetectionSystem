import hashlib
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from PIL import Image

from backend.evaluation.image_pilot_variants import pilot_partitions
from backend.evaluation.manifest import build_record
from backend.evaluation.sample_genimage import DATASET, FAMILIES, REVISION


class PilotTests(unittest.TestCase):
    def test_balanced_generator_split_and_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            records = []
            for family in FAMILIES:
                for label, folder in enumerate(("nature", "ai")):
                    path = Path(directory) / f"{len(records)}.png"
                    image = Image.new("RGB", (4, 4), (len(records), 10, 20))
                    image.save(path)
                    group = hashlib.sha256(f"{image.size}:".encode() + image.tobytes()).hexdigest()
                    records.append(build_record(
                        path, modality="image", label=("real", "fake")[label],
                        source=DATASET, group_id=group, generator_family=family,
                        metadata={"source_label": label, "revision": REVISION,
                                  "source_path": f"{family}/test/{folder}/{path.name}"},
                    ))
            train, validation, test = pilot_partitions(records)
            self.assertEqual([len(train), len(validation), len(test)], [4, 2, 2])
            self.assertEqual({r.generator_family for r in test}, {"glide"})
            for invalid in (records[:-1], records + records[:1],
                            [replace(records[0], label="fake"), *records[1:]],
                            [replace(records[0], group_id="../other"), *records[1:]]):
                with self.assertRaises(ValueError):
                    pilot_partitions(invalid)
