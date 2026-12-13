"""Route whole images by subject. Only fitted classifier scores vote."""

import json
import math
from pathlib import Path

POLICY = json.loads(Path(__file__).with_name("policy.json").read_text())
REVIEW_BELOW = 0.60


def route(faces):
    count = faces["faces_detected"]
    if count is None:
        reason = "Face detection was unavailable. Face edits could go undetected."
    elif count == 0:
        reason = "No face was detected. The generation model examines the whole image."
    elif count > 1:
        from ..origin.policy import dominant

        if len(faces.get("faces", [])) == count and dominant(
            [f["quality"]["face_height"] / min(faces["coordinate_size"]) for f in faces["faces"]]
        ):
            return "portrait", (
                f"Of {count} faces, one spans at least 20% of the shorter side and is at least twice as tall as the next. "
                "The full-frame portrait check is included. Background faces can affect it."
            )
        reason = (
            f"The detector found {count} faces. The portrait model was trained on single portraits only."
        )
    elif faces["faces"][0]["quality"]["face_height"] >= 0.20 * min(faces["coordinate_size"]):
        return "portrait", (
            "One face spans at least 20% of the shorter image side in height. "
            "The portrait model examines the full frame for patterns of facial editing."
        )
    else:
        reason = (
            "The face is too small for the portrait check. Its height is below 20% of the shorter side."
        )
    return "generation", reason


def logit(p):
    p = min(1 - 1e-6, max(1e-6, p))
    return math.log(p / (1 - p))


class ImageScorer:
    def score(self, report):
        ai = report["ai_detector"]
        task, reason = route(report["face_analysis"])
        raw = report.get("specialists", {}).get("scores", {}).get(task)
        flags = []
        if raw is None:
            task = "fallback"
            fake = ai["scores"]["fake"]
            confidence = ai["confidence"]
            model = ai.get("model", "Reference classifier")
            if "specialists" in report:
                reason = "The available model cannot complete the selected check."
                flags.append(
                    "The required specialist is unavailable. The reference score is shown for comparison."
                )
        else:
            a, b, bias = POLICY[task]["weights"]
            fake = 1 / (1 + math.exp(-(a * logit(raw) + b * logit(ai["scores"]["fake"]) + bias)))
            confidence = max(fake, 1 - fake)
            model = f"SigLIP / {task.title()} v{POLICY['version']}"
        if confidence < REVIEW_BELOW:
            flags.append(f"The larger class score falls below the {REVIEW_BELOW:.0%} review threshold.")
        meta = report.get("metadata")
        if meta and min(meta["width"], meta["height"]) < 64:
            flags.append("The shorter side is under 64 pixels. Too little detail survives resizing.")
        if meta and meta.get("uniform"):
            flags.append("The frame is a single color and lacks visual detail.")
        return {
            "prediction": "Inconclusive" if flags else "Fake" if fake >= 0.5 else "Real",
            "confidence": confidence,
            "task": task,
            "model": model,
            "route": reason,
            "review_reasons": flags,
            "version": POLICY["version"],
            "score_type": "winning class score, unverified as a probability on new sources",
            "review_below": REVIEW_BELOW,
            "manual_review": bool(flags),
            "authenticity_score": round(100 * (1 - fake), 2),
            "components": {"fake": fake, "real": 1 - fake},
        }


image_scorer = ImageScorer()
