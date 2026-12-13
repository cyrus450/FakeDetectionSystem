import unittest

import numpy as np
from PIL import Image
import torch

from backend.ai.image.inference import image_inference
from backend.ai.image.preprocessing import _load_image, preprocess_image


class ImagePreprocessingTests(unittest.TestCase):
    def test_checkpoint_processor_handles_grayscale_and_arrays(self):
        gray = Image.new("L", (21, 14), 128)
        pixels = preprocess_image(gray, image_inference.processor)["pixel_values"]
        self.assertEqual(tuple(pixels.shape), (1, 3, 224, 224))
        self.assertTrue(torch.isfinite(pixels).all())
        self.assertTrue(torch.equal(pixels, preprocess_image(np.asarray(gray), image_inference.processor)["pixel_values"]))

    def test_exif_orientation(self):
        im = Image.new("RGB", (20, 10))
        im.getexif()[274] = 6
        self.assertEqual(_load_image(im).size, (10, 20))
