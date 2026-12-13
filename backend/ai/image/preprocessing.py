"""Apply EXIF orientation and the processor distributed with the checkpoint."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageOps


def primary_image_format(image):
    """Pillow exposes a JPEG with a multi-picture index as an MPO container."""
    return "JPEG" if image.format == "MPO" else image.format


def _load_image(image):
    if isinstance(image, (str, Path)):
        with Image.open(image) as source:
            return ImageOps.exif_transpose(source).convert("RGB")
    if isinstance(image, np.ndarray):
        image = Image.fromarray(image)
    if isinstance(image, Image.Image):
        # The upload pipeline already provides an oriented RGB image.
        if image.mode == "RGB" and image.getexif().get(274, 1) == 1:
            return image
        return ImageOps.exif_transpose(image).convert("RGB")
    raise TypeError(f"Unsupported image type: {type(image)}")


def preprocess_image(image_path, processor):
    return processor(images=_load_image(image_path), return_tensors="pt")
