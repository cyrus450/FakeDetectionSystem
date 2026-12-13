"""Pure decision logic shared by offline tests and serving."""

import json
import math
from functools import lru_cache
from pathlib import Path

from ..decision.scorer import POLICY, logit

ROOT = Path(__file__).parent


@lru_cache
def policy():
    return json.loads((ROOT / "v3.json").read_text())


def legacy_policy():
    return json.loads((ROOT / "policy.json").read_text())


def sigmoid(z):
    return 1 / (1 + math.exp(-max(-40, min(40, z))))


def linear(x, model):
    return sigmoid(model["bias"] + sum(v * w for v, w in zip(x, model["weights"], strict=True)))


def residual_score(features, model):
    if "forest" not in model:
        return linear(features, model)
    # Match sklearn's single-precision splits without loading executable model files.
    from struct import pack, unpack

    x = unpack("22f", pack("22f", *features))
    total = 0.0
    for nodes in model["forest"]:
        node = nodes[0]
        while len(node) > 1:
            feature, threshold, left, right = node
            node = nodes[left if x[feature] <= threshold else right]
        total += node[0]
    return total / len(model["forest"])


def inputs(r, keys):
    return [max(-6, min(6, logit(r[k]))) for k in keys]


def dominant(heights):
    sizes = sorted(heights, reverse=True)
    return bool(sizes and sizes[0] >= 0.20 and (len(sizes) == 1 or sizes[0] >= 2 * sizes[1]))


def assess(r, cfg, adjustment=None):
    r = {**r, "forensic": residual_score(r["features"], cfg["residual"])}
    values = inputs(r, cfg["keys"])
    if limit := cfg.get("logit_limit"):
        values = [max(-limit, min(limit, x)) for x in values]
    gen = linear(values, cfg["model"])
    terms = [
        dict(name=k, value=r[k], log_odds=x, weight=w, contribution=x * w)
        for k, x, w in zip(cfg["keys"], values, cfg["model"]["weights"], strict=True)
    ]
    if cfg.get("version") == "3.0":
        from .v3 import combine

        return combine(r, cfg, gen, terms, adjustment)
    portrait = None
    if dominant(r["heights"]) and r.get("portrait") is not None:
        a, b, c = POLICY["portrait"]["weights"]
        portrait = sigmoid(a * logit(r["portrait"]) + b * logit(r["reference"]) + c)
    baseline = max(gen, portrait or 0)
    score = linear([logit(baseline)], adjustment) if adjustment else baseline
    flags = []
    if max(score, 1 - score) < cfg["threshold"]:
        flags.append(f"Neither visual class reached the {cfg['threshold']:.0%} review threshold.")
    if abs(r["swin"] - r["guard"]) >= 0.9:
        flags.append("SwinV2 and Guard differ by at least 90 percentage points on the full frame.")
    if score < 0.5 and max(r["reference"], r["generation"]) >= 0.95 and r["tile_mean"] >= 0.75:
        flags.append("Local crops and a SigLIP check contradict the photographic result.")
    return dict(
        terms=terms,
        intercept=cfg["model"]["bias"],
        forensic=r["forensic"],
        generation_score=gen,
        portrait_score=portrait,
        baseline=baseline,
        score=score,
        flags=flags,
    )


def apply(report, visual, adjustment=None):
    d = report["decision"]
    origin = report["origin"]
    faces = report["face_analysis"]
    if visual and d["task"] != "fallback":
        cfg = policy()
        r = {
            **visual,
            **report["specialists"]["scores"],
            "reference": report["ai_detector"]["scores"]["fake"],
            "heights": [
                f["quality"]["face_height"] / min(faces["coordinate_size"]) for f in faces["faces"]
            ],
        }
        result = assess(r, cfg, adjustment)
        score = result["score"]
        flags = result["flags"].copy()
        flags.extend(t for t in d["review_reasons"] if "threshold" not in t)
        if faces["status"] != "measured":
            flags.append("Face localization was unavailable.")
        if origin["status"] == "unverified":
            flags.append("The embedded source record failed verification.")
        if origin["status"] == "unavailable":
            flags.append("The source check could not be completed.")
        visual.update(result, inputs=cfg["keys"], policy_id=cfg["id"], adjusted=bool(adjustment))
        from backend.evaluation.vision.install import MODELS

        visual["checkpoints"] = {
            key: dict(repo=name, revision=rev, sha256=digest) for key, (name, rev, digest) in MODELS.items()
        }
        report["visual_analysis"] = visual
        d.update(
            prediction="Inconclusive" if flags else "Fake" if score >= 0.5 else "Real",
            confidence=max(score, 1 - score),
            model="Vision v"
            + cfg["version"]
            + " • "
            + cfg["id"]
            + (" + reviewed calibration" if adjustment else ""),
            review_reasons=flags,
            version=cfg["version"],
            review_below=cfg["threshold"],
            manual_review=bool(flags),
            authenticity_score=round(100 * (1 - score), 2),
            components={"fake": score, "real": 1 - score},
            score_type="Leading visual class score only. This does not measure accuracy or signature validity.",
        )
    elif d["task"] != "fallback":
        d.update(prediction="Inconclusive", manual_review=True)
        d["review_reasons"].append("The full visual ensemble was unavailable.")
    d.update(basis="visual", visual_prediction=d["prediction"], visual_warnings=d["review_reasons"].copy())
    d["visual_score"] = d["confidence"]
    if origin["kind"]:
        d.update(
            basis="signed",
            prediction="Fake",
            confidence=None,
            authenticity_score=None,
            manual_review=False,
            review_reasons=[],
            model="C2PA / " + d["model"],
        )
    d["label"] = (
        "AI-generated origin"
        if origin["kind"] == "generated"
        else "AI-edited content"
        if origin["kind"]
        else {
            "Real": "Likely photographic",
            "Fake": "Likely synthetic or edited",
            "Inconclusive": "Needs review",
        }[d["prediction"]]
    )
    if visual and "generation_score" in visual:
        src = visual["source"]
        # Never publish an unsupported nearest class.
        src["estimate"] = (
            src["family"]
            if d["basis"] == "visual"
            and d["prediction"] == "Fake"
            and visual["generation_score"] >= 0.9
            and src["similarity"] >= 0.65
            and src["margin"] >= 0.2
            else None
        )
        src.pop("family", None)
        src.pop("candidate", None)
        src["threshold"] = 0.65
        src["minimum_margin"] = 0.20
    if d["version"] == "3.0":
        from .v3 import interpret

        interpret(report)
    return d
