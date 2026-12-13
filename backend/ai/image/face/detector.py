"""Use the locally installed InsightFace detector and landmarks on CPU."""

from functools import cached_property
from pathlib import Path

import cv2
import numpy as np

from backend.ai.config import FACE_DETECTION_SIZE


class FaceDetector:
    @cached_property
    def app(self):
        from insightface.app import FaceAnalysis

        directory = Path.home() / ".insightface/models/buffalo_l"
        if not (directory / "det_10g.onnx").is_file():
            raise FileNotFoundError("Local buffalo_l detector unavailable")
        app = FaceAnalysis(name=str(directory), allowed_modules=["detection", "landmark_2d_106"],
                           providers=["CPUExecutionProvider"])
        # InsightFace merges both scales before landmark extraction. The smaller
        # grid handles frame-filling portraits, the larger one retains small faces.
        app.prepare(ctx_id=-1, det_size=[(128, 128), FACE_DETECTION_SIZE])
        return app

    def detect(self, source):
        image = source if isinstance(source, np.ndarray) else cv2.imread(str(source))
        if image is None:
            raise ValueError("Cannot decode image for face analysis")
        return self.app.get(image)


face_detector = FaceDetector()
