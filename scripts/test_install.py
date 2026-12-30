import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.model_files import inspect


class InstallerTests(unittest.TestCase):
    def test_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "checkpoint"
            files = {path: hashlib.sha256(b"original").hexdigest()}
            inspect(files, allow_missing=True)
            with self.assertRaises(ValueError):
                inspect(files)
            path.write_bytes(b"partial")
            with self.assertRaises(ValueError):
                inspect(files, allow_missing=True)
            self.assertEqual(path.read_bytes(), b"partial")
            inspect(files, repair=True)
            self.assertFalse(path.exists())
            self.assertEqual(next(Path(tmp).glob("*.backup-*")).read_bytes(), b"partial")
            path.write_bytes(b"original")
            inspect(files, repair=True)
            inspect(files)
