"""Measure native JPEG grid boundary differences on the native sampling grid."""

import numpy as np
from PIL import Image

from ..preprocessing import primary_image_format


class JPEGArtifactAnalyzer:
    def analyze(self, image_path):
        with Image.open(image_path) as image:
            if primary_image_format(image) != "JPEG":
                return self.measure(None)
            return self.measure(np.asarray(image.convert("L")))

    def measure(self, gray):
        result = dict.fromkeys(("vertical_block_score", "horizontal_block_score",
                                "vertical_std", "horizontal_std", "jpeg_artifact_score"))
        if gray is None:
            return {**result, "status": "not_applicable"}
        gray = gray.astype(np.int16)
        means = []
        for name, rows in (("vertical", gray.T), ("horizontal", gray)):
            indexes = np.arange(8, len(rows), 8)
            if indexes.size:
                diffs = np.abs(rows[indexes] - rows[indexes - 1]).mean(axis=1)
                result[f"{name}_block_score"] = float(diffs.mean())
                result[f"{name}_std"] = float(diffs.std())
                means.append(float(diffs.mean()))
        result["jpeg_artifact_score"] = float(np.mean(means)) if means else None
        return {**result, "status": "measured" if means else "insufficient_pixels"}


jpeg_analyzer = JPEGArtifactAnalyzer()
