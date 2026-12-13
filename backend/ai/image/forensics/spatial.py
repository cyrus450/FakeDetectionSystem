"""Image descriptors on a bounded, native-resolution, JPEG-grid-aligned crop."""

import cv2
import numpy as np

from .ela import ela_analyzer
from .jpeg import jpeg_analyzer
from .noise import noise_analyzer


def measure(image, *, is_jpeg):
    width, height = image.size
    left, top = (max(0, side - 1024) // 16 * 8 for side in image.size)
    box = (left, top, min(width, left + 1024), min(height, top + 1024))
    crop = image.crop(box).convert("RGB")
    gray = np.asarray(crop.convert("L"))
    ela = ela_analyzer.analyze(crop)
    noise = noise_analyzer.measure(gray)
    maps = {"ela": ela.pop("ela_image"), "noise": noise.pop("noise_map")}
    return {"ela": ela, "noise": noise, "jpeg": jpeg_analyzer.measure(gray if is_jpeg else None),
            "spatial": descriptors(gray), "forensic_crop": box}, maps


def descriptors(gray):
    height, width = gray.shape
    centered = gray.astype(np.float32) - float(gray.mean())
    spectrum = np.abs(np.fft.rfft2(centered)) ** 2
    # Correct one-sided energy for frequencies with a conjugate counterpart.
    spectrum[:, 1:(-1 if width % 2 == 0 else None)] *= 2
    radii = np.hypot(np.fft.fftfreq(height)[:, None], np.fft.rfftfreq(width))
    total = spectrum.sum()
    fft = float(spectrum[radii >= 0.25].sum() / total) if total else None
    dct = None
    if min(gray.shape) >= 2:
        even = centered[:height // 2 * 2, :width // 2 * 2]
        power = cv2.dct(even) ** 2
        power[0, 0] = 0
        y, x = np.indices(power.shape)
        if power.sum():
            dct = float(power[np.hypot(y / (2 * even.shape[0]), x / (2 * even.shape[1])) >= 0.25].sum() / power.sum())
    entropy = None
    if min(gray.shape) >= 3:
        center = gray[1:-1, 1:-1]
        codes = np.zeros_like(center)
        for bit, (dy, dx) in enumerate(((0,0),(0,1),(0,2),(1,2),(2,2),(2,1),(2,0),(1,0))):
            neighbor = gray[dy:dy + center.shape[0], dx:dx + center.shape[1]]
            codes |= (neighbor >= center).astype(np.uint8) << bit
        hist = np.bincount(codes.ravel(), minlength=256) / codes.size
        entropy = float(-np.sum(hist[hist > 0] * np.log2(hist[hist > 0])))
    tiles = [tile for band in np.array_split(gray, min(3, height))
             for tile in np.array_split(band, min(3, width), axis=1)]
    return {"fft_high_frequency_fraction": fft, "dct_high_frequency_fraction": dct,
            "lbp_entropy_bits": entropy, "laplacian_variance": float(cv2.Laplacian(gray, cv2.CV_32F).var()),
            "edge_fraction": float(np.mean(cv2.Canny(gray, 50, 150) > 0)),
            "tile_luminance_range": float(np.ptp([tile.mean() for tile in tiles])),
            "dark_pixel_fraction": float(np.mean(gray < 32))}
