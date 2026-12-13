"""Unsigned capture evidence. No locations, prompt text, identities or serial numbers."""

import math

import cv2
import numpy as np
from defusedxml import ElementTree as XML
from defusedxml.common import DefusedXmlException


def xmp_fields(raw):
    if isinstance(raw, str):
        raw = raw.encode()
    if not isinstance(raw, bytes) or len(raw) > 262144:
        return {}
    fields = {}
    try:
        root = XML.fromstring(raw.strip(b" \n\r\t\x00"), forbid_dtd=True)
    except (ValueError, XML.ParseError, DefusedXmlException, LookupError):
        return {}
    allowed = {
        "Credit",
        "CreatorTool",
        "DigitalSourceType",
        "HDRGainMapVersion",
        "HDRGainMapHeadroom",
        "SceneCaptureType",
        "CustomRendered",
    }
    for node in root.iter():
        for k, v in [(node.tag, node.text), *node.attrib.items()]:
            name = k.split("}")[-1]
            if name in allowed and isinstance(v, str):
                fields[name] = v.strip()[:180]
    return fields


def camera_hints(im, exif, tags):
    from .provenance import AI, EDIT, clean

    fields = xmp_fields(im.info.get("xmp", im.info.get("XML:com.adobe.xmp")))
    source = fields.get("DigitalSourceType", "")
    if source in {
        f"{schema}://cv.iptc.org/newscodes/digitalsourcetype/{name}"
        for schema in ("http", "https")
        for name in (AI, EDIT, "digitalCapture", "compositeCapture", "minorHumanEdits")
    }:
        tags["XMP source hint"] = source.rsplit("/", 1)[-1]
    text = " ".join(
        [
            fields.get("Credit", ""),
            fields.get("CreatorTool", ""),
            tags.get("Software", ""),
            tags.get("Export tool", ""),
        ]
    ).casefold()
    for tool in (
        "Apple Photos Clean Up",
        "Google Photos Magic Eraser",
        "Magic Editor",
        "Generative Fill",
        "Adobe Firefly",
    ):
        if tool.casefold() in text:
            tags["Editing credit"] = tool
            break
    for editor in ("Lightroom", "Photoshop", "Snapseed", "VSCO", "GIMP", "Capture One", "Pixelmator"):
        if editor.casefold() in text:
            tags["Editor"] = editor
            break
    if fields.get("HDRGainMapVersion") or fields.get("HDRGainMapHeadroom"):
        tags["HDR"] = "Gain map declared"
    if im.format == "MPO":
        tags["JPEG structure"] = f"Primary photo plus {im.n_frames - 1} additional image(s)"
    info = exif.get_ifd(34665)
    tags["Lens"] = clean(info.get(42036))
    scene = {1: "Landscape", 2: "Portrait", 3: "Night"}.get(info.get(41990))
    if scene:
        tags["Scene setting"] = scene
    if info.get(42080) == 2:
        tags["Processing"] = "EXIF reports a composite. The processing method is unspecified."
    if info.get(42080) == 3:
        tags["Processing"] = "EXIF reports a composite made during capture."
    for code, name, unit in [
        (34855, "Sensitivity", " ISO"),
        (33437, "Aperture", ""),
        (33434, "Exposure", " s"),
        (37386, "Focal length", " mm"),
    ]:
        try:
            value = float(info.get(code))
        except (TypeError, ValueError, ZeroDivisionError, OverflowError):
            continue
        if 0 < value < 1e7 and math.isfinite(value):
            tags[name] = ("f/" if code == 33437 else "") + f"{value:.4g}" + unit


def sensor_readings(rgb):
    """Measure sampling regularity without assuming an unprocessed Bayer pattern."""
    w, h = rgb.size
    size = min(w, h, 512) // 2 * 2
    if size < 32:
        return []
    x, y = (w - size) // 2, (h - size) // 2
    crop = np.asarray(rgb.crop((x, y, x + size, y + size)), dtype=np.float32)
    gray = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
    smooth = cv2.GaussianBlur(gray, (5, 5), 1.0)
    grad = cv2.magnitude(cv2.Sobel(smooth, cv2.CV_32F, 1, 0), cv2.Sobel(smooth, cv2.CV_32F, 0, 1))
    residual = gray - smooth
    subset = residual[grad <= np.quantile(grad, 0.25)]
    sigma = 1.4826 * np.median(np.abs(subset - np.median(subset)))
    phases = [residual[i::2, j::2].std() for i in (0, 1) for j in (0, 1)]
    color = crop[:, :, 1] - (crop[:, :, 0] + crop[:, :, 2]) / 2
    a = color - cv2.GaussianBlur(color, (3, 3), 0)
    denom = float((a * a).mean())
    corr = float((a[:, :-2] * a[:, 2:]).mean() / (denom + 1e-8))
    return [
        dict(
            title="Smooth-area residual",
            value=f"{sigma:.3f} levels",
            detail="Robust brightness spread in the least textured quarter of the central crop. Denoising, compression and natural texture can all change it.",
        ),
        dict(
            title="Pixel grid variation",
            value=f"{max(phases) - min(phases):.3f} levels",
            detail="Spread in residual noise across four positions on a repeating 2 × 2 grid. Demosaicing or resampling may change this pattern.",
        ),
        dict(
            title="Color residual correlation",
            value=f"{corr:.3f}" if denom > 1e-8 else "Unavailable",
            detail="Similarity of green-channel residuals relative to red and blue two pixels apart. This cannot identify a physical sensor or prove camera capture.",
        ),
    ]
