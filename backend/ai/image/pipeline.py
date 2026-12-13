"""One frozen vision pass, a task-specific classifier and descriptive evidence."""

import base64
import logging
from io import BytesIO

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps

from .decision.scorer import POLICY, image_scorer, route
from .explainability.report import report_formatter
from .face.pipeline import face_pipeline
from .forensics.spatial import measure
from .inference import image_inference
from .model_loader import image_loader
from .origin.capture import sensor_readings
from .origin.policy import apply, policy
from .origin.provenance import inspect_origin
from .origin.visual import inspect_batch, survey
from .preprocessing import primary_image_format


def preview(image):
    image = image.copy()
    image.thumbnail((640, 640))
    buffer = BytesIO()
    image.convert("RGB").save(buffer, format="JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


class ImagePipeline:
    def __init__(self):
        self.specialists = image_loader.specialists

    def analyze(self, image_path, adjustment=None):
        origin = inspect_origin(image_path)
        with Image.open(image_path) as source:
            metadata = {
                "format": primary_image_format(source),
                "width": source.width,
                "height": source.height,
                "exif_present": bool(source.getexif()),
                "orientation": source.getexif().get(274, 1),
                "color_mode": source.mode,
            }
            if source.format == "MPO":
                # Inspect the original bytes for provenance, but only the primary
                # photo for visual evidence. Never resave the upload as a JPEG.
                source.seek(0)
                metadata.update(container="MPO", image_count=source.n_frames, analyzed_index=0)
            # Never classify hidden RGB values under fully transparent pixels.
            visible = source
            if "A" in source.getbands() or "transparency" in source.info:
                rgba = source.convert("RGBA")
                if rgba.getchannel("A").getextrema()[0] < 255:
                    visible = Image.new("RGB", source.size, "white")
                    visible.paste(rgba, mask=rgba.getchannel("A"))
                    visible.info.update(source.info)
                    metadata["alpha_background"] = "white"
            measurements, maps = measure(visible, is_jpeg=metadata["format"] == "JPEG")
            rgb = ImageOps.exif_transpose(visible).convert("RGB")
        metadata["uniform"] = all(a == b for a, b in rgb.getextrema())
        if max(rgb.size) > 1024:
            size = tuple(max(1, round(dim * 1024 / max(rgb.size))) for dim in rgb.size)
            frame = rgb.resize(size, Image.Resampling.BICUBIC)
        else:
            frame = rgb.copy()
        faces = face_pipeline.analyze(cv2.cvtColor(np.asarray(frame), cv2.COLOR_RGB2BGR))
        task, _ = route(faces)
        heads = tuple(h for h in self.specialists if h.task in ("generation", task))
        ai = image_inference.predict(rgb, attribution=True, specialists=heads, task=task)
        sensitivity = ai.pop("sensitivity_map")
        raw = ai.pop("specialist_scores", {})
        visuals = {
            "original": preview(frame),
            "ela": preview(maps["ela"]),
            "noise": preview(ImageOps.autocontrast(Image.fromarray(maps["noise"].astype(np.uint8)))),
        }
        if sensitivity is not None:
            visuals["sensitivity"] = preview(sensitivity)
        if faces["faces"]:
            draw = ImageDraw.Draw(frame)
            for face in faces["faces"]:
                draw.rectangle(face["bbox"], outline="#3affdc", width=2)
                for x, y in face["landmarks"]["landmarks"]:
                    draw.ellipse((x - 1, y - 1, x + 1, y + 1), fill="#ffda75")
            visuals["faces"] = preview(frame)
        report = {
            "image": str(image_path),
            "ai_detector": ai,
            "face_analysis": faces,
            **measurements,
            "metadata": metadata,
            "visuals": {"files": visuals},
            "specialists": {
                "scores": raw,
                "layers": {h.task: h.layer for h in heads},
                "encoder": POLICY["encoder"] if heads else None,
            },
        }
        decision = report["decision"] = image_scorer.score(report)
        report["origin"] = origin
        visual = None
        if decision["task"] != "fallback" and "generation" in raw:
            try:
                policy()
                visual = inspect_batch([rgb], [faces])[0]
                visual["size"] = list(rgb.size)
            except Exception:
                logging.getLogger(__name__).warning("Vision ensemble unavailable", exc_info=True)
        if visual:
            visual["sampling"] = sensor_readings(rgb)
            try:
                visual["scan"] = survey(rgb)
            except Exception:
                logging.getLogger(__name__).warning("Context windows unavailable", exc_info=True)
                visual["scan"] = []
        decision = apply(report, visual, adjustment)
        summary = decision.get("summary") or " ".join(decision["review_reasons"])
        if not visual and origin["kind"]:
            summary = (
                "The trusted record declares AI involvement. The complete visual analysis was unavailable."
            )
        scores = {
            "prediction": decision["prediction"],
            "confidence": decision["confidence"],
            "confidence_percent": round(decision["confidence"] * 100, 2)
            if decision["confidence"] is not None
            else None,
        }
        explanation = report["explanation"] = {
            **scores,
            "summary": summary,
            "analysis": [
                decision["route"],
                "Class scores describe visual patterns only. They cannot verify origin, identity or intent.",
                "A signed AI declaration takes priority. Missing metadata carries no vote.",
                "The generation check can miss new tools. A face check can miss edits or mistake natural features for alterations.",
                "The heat map describes the SigLIP check alone. No region proves that an edit occurred.",
                *decision["visual_warnings"],
            ],
        }
        if visual:
            explanation["analysis"].append(report["assessment"]["limitations"])
        if metadata.get("container") == "MPO":
            explanation["analysis"].append(
                f"This multi-picture JPEG contains {metadata['image_count']} images. "
                "Only the primary photo was analyzed."
            )
        if metadata.get("alpha_background"):
            explanation["analysis"].append(
                "Transparent areas were composited on white before all measurements and model checks."
            )
        report["formatted_report"] = report_formatter.build(report)
        report["professional_report"] = {
            **scores,
            "authenticity_score": decision["authenticity_score"],
            "explanation": explanation,
            "forensics": report["formatted_report"]["forensics"],
            "visuals": visuals,
            "recommendation": [
                "Obtain the earliest available file and compare its source and editing history.",
                "Inspect a higher-resolution copy before drawing conclusions about local edits.",
                "For consequential decisions, seek independent human verification.",
            ],
            "risk": {"status": "review" if decision["manual_review"] else decision["basis"]},
        }
        return report


image_pipeline = ImagePipeline()
