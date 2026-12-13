"""Load one checkpoint and its matching processor on the shared inference device."""

import os

from transformers import AutoImageProcessor, AutoModelForImageClassification

from backend.ai.common.device import DEVICE
from backend.ai.config import IMAGE_MODEL_NAME, IMAGE_WEIGHTS_DIR

MODEL_DIR = IMAGE_WEIGHTS_DIR / "deepfake_detector_v1"


def load_image_detector(name=None, source=None):
    name = name or os.getenv("IMAGE_MODEL", IMAGE_MODEL_NAME)
    if source is None:
        source = MODEL_DIR if name == IMAGE_MODEL_NAME and MODEL_DIR.is_dir() else name
    model = AutoModelForImageClassification.from_pretrained(source).eval().to(DEVICE)
    processor = AutoImageProcessor.from_pretrained(source)
    return {"name": name, "checkpoint": str(source), "model": model,
            "processor": processor, "device": next(model.parameters()).device}


load_siglip_model = load_image_detector
