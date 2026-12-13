"""Localize faces and describe their geometry without assigning authenticity."""

import logging
import cv2
import numpy as np

from .detector import face_detector
from .landmarks import landmark_analyzer
from .quality import face_quality
from .consistency import face_geometry


class FacePipeline:
    def analyze(self, source):
        image = source if isinstance(source, np.ndarray) else cv2.imread(str(source))
        try:
            raw = face_detector.detect(image)
            faces = [{"bbox": face.bbox.tolist(), "confidence": float(face.det_score),
                      "quality": face_quality.analyze(image, face), "geometry": face_geometry.analyze(face),
                      "landmarks": landmark_analyzer.extract(face)} for face in raw]
        except Exception:
            # Optional ONNX providers have their own exception hierarchy.
            logging.getLogger(__name__).warning("Face analysis unavailable", exc_info=True)
            return {"status": "unavailable", "faces_detected": None, "faces": []}
        return {"status": "measured", "faces_detected": len(faces), "faces": faces,
                "coordinate_size": [image.shape[1], image.shape[0]]}


face_pipeline = FacePipeline()
