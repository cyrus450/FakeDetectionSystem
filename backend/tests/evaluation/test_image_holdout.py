from contextlib import nullcontext
from dataclasses import replace
import hashlib
from io import BytesIO
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from backend.evaluation.image_holdout import checked_split, evaluate, paired_interval, prepare, select
from backend.evaluation.manifest import build_record
from backend.evaluation.sample_image_holdout import DATASET, FACE_SOURCE, GENERATORS, REVISION, RangeFile


class HoldoutTests(unittest.TestCase):
    def test_ranges_are_bounded_and_seekable(self):
        response = SimpleNamespace(status_code=206, headers={"Content-Range": "bytes 2-5/6"},
                                   raw=BytesIO(b"cdef"), raise_for_status=lambda: None)
        session = Mock()
        session.get.return_value = nullcontext(response)
        stream = RangeFile(session, "https://example.test", 6, 4)
        stream.seek(-4, 2)
        self.assertEqual(stream.read(2), b"cd")
        stream.seek(3)
        self.assertEqual(stream.read(), b"def")
        self.assertEqual(session.get.call_count, 1)
        stream.seek(0)
        with self.assertRaisesRegex(ValueError, "budget"):
            stream.read()
        for status in (200, 206):
            response.status_code = status
            with self.assertRaisesRegex(ValueError, "range"):
                RangeFile(session, "https://example.test", 6, 10).read()

    def test_variants_and_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.png"
            Image.new("RGBA", (13, 26), "blue").save(path)
            self.assertEqual(prepare(path, "native").size, (13, 26))
            self.assertEqual(prepare(path, "jpeg80_256").size, (256, 256))
        rows = [SimpleNamespace(label=label, generator_family="demo") for label in ("real", "fake")]
        good, wrong = [0.1, 0.8], [0.9, 0.3]
        best, worst = evaluate(rows, good), evaluate(rows, wrong)
        self.assertEqual(select({"a": {"native": best, "matched": worst},
                                 "b": {"native": best, "matched": best}}), "b")
        self.assertEqual(paired_interval(rows, wrong, good)["bootstrap_95_pp"], [100, 100])
        with self.assertRaises(ValueError):
            evaluate(rows, [float("nan"), 0])

    @patch("backend.evaluation.image_holdout.pilot_partitions", return_value=((), (), ()))
    def test_duplicates_mislabels_and_unpaired_faces_are_rejected(self, _):
        with tempfile.TemporaryDirectory() as directory:
            def fixture(i, source, family, name, category, label, group=None):
                path = Path(directory) / f"{i}.png"
                image = Image.new("RGB", (2, 2), (i // 256, i % 256, 0))
                image.save(path)
                digest = hashlib.sha256(f"{image.size}:".encode() + image.tobytes()).hexdigest()
                return build_record(path, modality="image", label=label, source=source,
                                    generator_family=family, group_id=group or digest,
                                    metadata={"category": category, "source_path": name,
                                              "pixels": digest, "revision": REVISION,
                                              "source_label": int(label == "fake")})

            generators, portraits = [], []
            for family in GENERATORS:
                for label, folder in (("real", "nature"), ("fake", "ai")):
                    for _ in range(64):
                        i = len(generators)
                        generators.append(fixture(i, DATASET, family, f"{family}/test/{folder}/{i}.png",
                                                  folder, label))
            for category in ("real", "swap", "fake"):
                for i in range(48):
                    stem = i + (100 if category == "fake" else 0)
                    portraits.append(fixture(500 + len(portraits), FACE_SOURCE, None,
                                             f"{category}/images/{stem}.png", category,
                                             "real" if category == "real" else "fake", f"segdeep-{stem}"))
            self.assertEqual(len(checked_split([], generators, portraits).test), 528)
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                checked_split([], generators[:1] + generators, portraits)
            with self.assertRaisesRegex(ValueError, "provenance"):
                checked_split([], [replace(generators[0], label="fake")] + generators[1:], portraits)
            with self.assertRaisesRegex(ValueError, "portrait cohort"):
                checked_split([], generators, portraits[1:])
