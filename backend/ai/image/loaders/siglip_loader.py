"""Compatibility import for the former duplicate image loader."""

from .image_detector_loader import load_image_detector as load_siglip_model

__all__ = ["load_siglip_model"]
