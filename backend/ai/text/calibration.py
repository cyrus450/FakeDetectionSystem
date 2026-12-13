"""Apply only the versioned, validated policy tied to the local numeric weights."""

import json
from functools import lru_cache
from hashlib import sha256

import numpy as np
from scipy.special import expit

from backend.ai.config import PROJECT_DIR, TEXT_WEIGHTS_DIR

from .features import HASHER, STYLE, clean_line, matrix

REPORT = PROJECT_DIR / "reports/text/evaluation.json"
SIGNALS = TEXT_WEIGHTS_DIR / "signals.npz"
LABELS = {
    "roberta": (
        "HC3 RoBERTa",
        "Pretrained detector comparing human answers with ChatGPT answers.",
    ),
    "e5": (
        "E5 Small",
        "Compact detector fine-tuned by MayZhou and collaborators on RAID writing.",
    ),
    "desklib": (
        "Desklib DeBERTa",
        "A DeBERTa-v3 large encoder with masked mean pooling and a single classification output.",
    ),
    "style": (
        "Writing style",
        "Local logistic model using the 13 writing-style measurements, calculated per passage.",
    ),
    "patterns": (
        "Character patterns",
        "Local logistic model over hashed groups of three to five characters. Capitalization and whitespace are normalized.",
    ),
    "embedding": (
        "E5 passage features",
        "Local linear classifier trained on 384 values from the ninth layer of the frozen E5 encoder.",
    ),
}


@lru_cache
def assets():
    data = json.loads(REPORT.read_text())
    if (
        data["version"] != "1.1"
        or list(STYLE) != data["style_features"]
        or sha256(SIGNALS.read_bytes()).hexdigest() != data["weights_sha256"]
    ):
        raise ValueError("Text calibration does not match the active features")
    with np.load(SIGNALS, allow_pickle=False) as f:
        weights = {k: f[k] for k in f.files}
    if any(not np.isfinite(x).all() for x in weights.values()):
        raise ValueError("Invalid text coefficients")
    return data, weights


def combine(values, policy):
    features = np.column_stack([values[key] for key in policy["inputs"]])
    coef = np.array(policy["coefficients"])
    return expit(features @ coef[:-1] + coef[-1])


def infer(texts, *, comparison=True):
    from .encoders import encode

    evaluation, weights = assets()
    policy = evaluation["candidates"][evaluation["selected"]]
    needed = set(LABELS if comparison else policy["inputs"])
    texts = [clean_line(t) for t in texts]
    values, counts = {}, {}
    vectors = None
    for key in ("e5", "roberta", "desklib"):
        if key in needed or (key == "e5" and "embedding" in needed):
            features, n = encode(key, texts, batch_size=8 if key == "desklib" else 12)
            counts[key] = int(n.sum())
            values[key] = features[:, 0]
            if key == "e5":
                vectors = features[:, 1:]
    for key in ("embedding", "style", "patterns"):
        if key not in needed:
            continue
        x = (
            vectors
            if key == "embedding"
            else matrix(texts)
            if key == "style"
            else HASHER.transform(texts)
        )
        coef = weights[key]
        values[key] = x @ coef[:-1] + coef[-1]
    return combine(values, policy), values, vectors, counts


def band(p, low, high):
    return "ai" if p >= high else "human" if p <= low else "review"


def decide(scores, words, low, high):
    p = float(np.average(scores, weights=words))
    votes = {band(s, low, high) for s, n in zip(scores, words) if n >= 80}
    mixed = {"human", "ai"} <= votes
    state = "mixed" if mixed else band(p, low, high)
    return state, p
