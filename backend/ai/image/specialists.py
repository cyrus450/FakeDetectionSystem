"""Small linear classifiers on a frozen SigLIP image encoder, for local research."""

from dataclasses import dataclass
import hashlib
import json
import logging
import os
from pathlib import Path

import numpy as np
import torch

from backend.ai.config import IMAGE_WEIGHTS_DIR
from .decision.scorer import POLICY

ARTIFACT_DIR = IMAGE_WEIGHTS_DIR / "specialists"
LAYERS = (3, 6, 9, 12)
TASKS = ("generation", "portrait")
SCHEMA = "siglip-patch-mean-std-v1"


def fingerprint(directory):
    """Bind coefficients to the exact vision weights, processor and label mapping."""
    digest = hashlib.sha256()
    for name in ("config.json", "preprocessor_config.json", "model.safetensors"):
        with (Path(directory) / name).open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    return digest.hexdigest()


def pooled_features(states, layer):
    patches = states[layer].detach()
    if patches.ndim != 3 or patches.shape[1:] != (196, 768):
        raise ValueError("Expected the 224px SigLIP patch grid")
    pooled = torch.cat((patches.mean(dim=1), patches.std(dim=1, correction=0)), dim=1)
    return pooled.cpu().numpy()


@dataclass(frozen=True)
class Specialist:
    task: str
    layer: int
    coefficients: np.ndarray
    intercept: float
    encoder: str

    def __post_init__(self):
        if self.task not in TASKS or self.layer not in LAYERS:
            raise ValueError("Unknown specialist configuration")
        if (self.coefficients.shape != (1536,) or not np.isfinite(self.coefficients).all()
                or not np.isfinite(self.intercept)):
            raise ValueError("Invalid specialist coefficients")

    def scores(self, features):
        x = np.asarray(features, dtype=np.float64)
        if x.ndim != 2 or x.shape[1] != 1536 or not np.isfinite(x).all():
            raise ValueError("Invalid specialist input")
        logits = x @ self.coefficients + self.intercept
        return 1 / (1 + np.exp(-np.clip(logits, -60, 60)))

    def save(self, directory=ARTIFACT_DIR):
        directory.mkdir(exist_ok=True, parents=True)
        dest = directory / f"{self.task}.json"
        tmp = dest.with_suffix(".pending")
        tmp.write_text(json.dumps({
            "schema": SCHEMA, "encoder": self.encoder, "task": self.task, "layer": self.layer,
            "coefficients": self.coefficients.tolist(), "intercept": self.intercept,
        }, allow_nan=False))
        tmp.replace(dest)

    @classmethod
    def load(cls, task, encoder, directory=ARTIFACT_DIR):
        if task not in TASKS:
            raise ValueError("Unknown specialist")
        data = json.loads((directory / f"{task}.json").read_text())
        if data["schema"] != SCHEMA or data["task"] != task or data["encoder"] != encoder:
            raise ValueError("Specialist does not match the active encoder or requested task")
        return cls(task, data["layer"], np.asarray(data["coefficients"], dtype=np.float64),
                   float(data["intercept"]), encoder)


def configured_heads(checkpoint):
    """Load only artifacts that match the fitted decision policy."""
    if os.getenv("IMAGE_SPECIALISTS", "1") != "1":
        return ()
    logger = logging.getLogger(__name__)
    try:
        encoder = fingerprint(checkpoint)
    except OSError:
        logger.warning("Local specialist checkpoint could not be verified")
        return ()
    heads = []
    for task in TASKS:
        try:
            digest = hashlib.sha256((ARTIFACT_DIR / f"{task}.json").read_bytes()).hexdigest()
            if encoder != POLICY["encoder"] or digest != POLICY[task]["head_sha256"]:
                raise ValueError("Weights differ from the fitted policy")
            heads.append(Specialist.load(task, encoder))
        except (OSError, KeyError, ValueError, TypeError, OverflowError) as exc:
            logger.warning("Skipping %s specialist: %s", task, exc)
    return tuple(heads)


def compare(heads, states):
    """Return raw scores for all applicable heads from the same encoder pass."""
    scores = {}
    features = {}
    for head in heads:
        try:
            if head.layer not in features:
                features[head.layer] = pooled_features(states, head.layer)
            scores[head.task] = float(head.scores(features[head.layer])[0])
        except (IndexError, RuntimeError, TypeError, ValueError):
            logging.getLogger(__name__).warning("Skipping invalid %s features", head.task, exc_info=True)
    return scores
