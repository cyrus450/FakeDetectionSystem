"""Fit numeric classifiers without updating public encoders or touching user uploads."""

import json
import math
from collections import Counter
from hashlib import sha256
from pathlib import Path

import numpy as np
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, confusion_matrix, roc_auc_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from backend.ai.config import TEXT_WEIGHTS_DIR
from backend.ai.text.features import HASHER, STYLE, char_counts, matrix

from .corpus import DATA, MANIFEST

DEST = Path("reports/text")
WEIGHTS = TEXT_WEIGHTS_DIR / "signals.npz"


def read_data():
    rows = [json.loads(s) for s in MANIFEST.read_text().splitlines()]
    groups = {}
    for r in rows:
        for key in [r["group"], sha256(r["text"].casefold().encode()).hexdigest()]:
            if groups.setdefault(key, r["split"]) != r["split"]:
                raise ValueError("Repeated source across partitions")
    return (
        rows,
        np.array([r["label"] for r in rows]),
        np.array([r["split"] for r in rows]),
    )


def load(key):
    with np.load(DATA / (key + ".npz"), allow_pickle=False) as data:
        if data["digest"].item() != sha256(MANIFEST.read_bytes()).hexdigest():
            raise ValueError("Stale features")
        return data["values"]


def fit(x, y, strength=1.0, scale=True):
    if scale:
        scaler = StandardScaler().fit(x)
        z = scaler.transform(x)
    else:
        z = x
    model = LogisticRegression(C=strength, max_iter=1000, class_weight="balanced").fit(
        z, y
    )
    w = model.coef_[0].copy()
    b = model.intercept_[0]
    if scale:
        w /= scaler.scale_
        b -= w @ scaler.mean_
    if not np.allclose(model.decision_function(z), x @ w + b, atol=1e-7):
        raise ValueError("Coefficient export failed")
    return np.r_[w, b]


def train_signals(rows, y, split):
    texts = [r["text"] for r in rows]
    train = split == "train"
    weights = {
        "counts": char_counts(
            t for t, ok, label in zip(texts, train, y) if ok and not label
        )
    }
    values = {}
    for name, data, c in [
        ("style", matrix(texts), 0.1),
        ("patterns", HASHER.transform(texts), 10.0),
        ("embedding", load("e5")[:, 1:], 0.01),
    ]:
        coef = fit(data[train], y[train], c, name != "patterns")
        weights[name] = coef
        values[name] = data @ coef[:-1] + coef[-1]
        print(name, "fitted", flush=True)
    np.savez_compressed(WEIGHTS, **weights)
    np.savez(
        DATA / "local.npz", **values, digest=sha256(MANIFEST.read_bytes()).hexdigest()
    )


def interval(k, n):
    if not n:
        return None
    p = k / n
    z = 1.96
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [(p + z * z / (2 * n) + sign * half) / (1 + z * z / n) for sign in (-1, 1)]


def metrics(y, p, low, high):
    tn, fp, fn, tp = map(int, confusion_matrix(y, p >= 0.5, labels=[0, 1]).ravel())
    decided = (p <= low) | (p >= high)
    correct = int(((p >= 0.5) == y)[decided].sum())
    flags = int(((y == 0) & (p >= high)).sum())
    misses = int(((y == 1) & (p <= low)).sum())
    ece = 0.0
    for bucket in np.unique(np.minimum((p * 10).astype(int), 9)):
        m = np.minimum((p * 10).astype(int), 9) == bucket
        ece += abs(float((y[m] - p[m]).sum())) / len(y)
    return {
        "n": len(y),
        "human": tn + fp,
        "ai": tp + fn,
        "accuracy": (tn + tp) / len(y),
        "ci": interval(tn + tp, len(y)),
        "balanced_accuracy": (tn / (tn + fp) + tp / (tp + fn)) / 2,
        "precision": tp / max(1, tp + fp),
        "recall": tp / (tp + fn),
        "specificity": tn / (tn + fp),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn),
        "auc": float(roc_auc_score(y, p)),
        "average_precision": float(average_precision_score(y, p)),
        "brier": float(np.mean((p - y) ** 2)),
        "ece": ece,
        "confusion": [[tn, fp], [fn, tp]],
        "review": int((~decided).sum()),
        "false_flags": flags,
        "misses": misses,
        "correct": correct,
        "flag_rate": flags / (tn + fp),
        "flag_ci": interval(flags, tn + fp),
        "ai_recall": float(((p >= high) & (y == 1)).sum() / (tp + fn)),
        "coverage": float(decided.mean()),
    }


def choose(raw, y, split):
    stack = split == "stack"
    valid = split == "validation"
    threshold = split == "threshold"
    models = {k: [k] for k in raw}
    models["compact"] = [k for k in raw if k != "desklib"]
    models["learned"] = list(raw)
    models["signals"] = ["embedding", "patterns", "style"]
    models["neural"] = [k for k in ("roberta", "e5", "desklib") if k in raw]
    if "desklib" in raw:
        models["specialists"] = ["desklib", "embedding", "patterns"]
    candidates = {}
    for name, inputs in models.items():
        x = np.column_stack([raw[key] for key in inputs])
        coef = fit(x[stack], y[stack], 0.25)
        p = expit(x @ coef[:-1] + coef[-1])
        val = metrics(y[valid], p[valid], 0.35, 0.65)
        candidates[name] = {
            "inputs": inputs,
            "coefficients": coef.tolist(),
            "validation": val,
        }
    best = min(candidates, key=lambda k: candidates[k]["validation"]["brier"])
    policy = candidates[best]
    print(
        "Selected",
        best,
        [(k, round(v["validation"]["brier"], 4)) for k, v in candidates.items()],
    )
    w = np.array(policy["coefficients"])
    p = expit(np.column_stack([raw[k] for k in policy["inputs"]]) @ w[:-1] + w[-1])
    # Reserve a distinct partition for operating thresholds. Bound both tails.
    high = max(0.65, float(np.quantile(p[threshold & (y == 0)], 0.99, method="higher")))
    low = min(0.35, float(np.quantile(p[threshold & (y == 1)], 0.05, method="lower")))
    return best, candidates, p, low, high


def supplement(rows, raw):
    from .supplement import EXTRA

    extra = [json.loads(line) for line in EXTRA.read_text().splitlines()]
    checksum = sha256(EXTRA.read_bytes()).hexdigest()
    texts = [r["text"] for r in extra]
    with np.load(WEIGHTS, allow_pickle=False) as weights:
        for key in ("e5", "roberta", "desklib"):
            with np.load(
                DATA / ("supplement-" + key + ".npz"), allow_pickle=False
            ) as data:
                if data["digest"].item() != checksum:
                    raise ValueError("Stale supplemental features")
                values = data["values"]
                raw[key] = np.r_[raw[key], values[:, 0]]
                if key == "e5":
                    vectors = values[:, 1:]
        for key, x in [
            ("style", matrix(texts)),
            ("patterns", HASHER.transform(texts)),
            ("embedding", vectors),
        ]:
            coef = weights[key]
            raw[key] = np.r_[raw[key], x @ coef[:-1] + coef[-1]]
    all_rows = rows + extra
    if len({r["text"].casefold() for r in all_rows}) != len(all_rows):
        raise ValueError("Duplicate supplemental text")
    return (
        all_rows,
        np.array([r["label"] for r in all_rows]),
        np.array([r["split"] for r in all_rows]),
    )


def evaluate(rows, y, split, *, pilot=False):
    with np.load(DATA / "local.npz") as data:
        if data["digest"].item() != sha256(MANIFEST.read_bytes()).hexdigest():
            raise ValueError("Stale local models")
        raw = {k: data[k] for k in ("style", "patterns", "embedding")}
    for name in ("e5", "roberta", "desklib"):
        raw[name] = load(name)[:, 0]
    if not pilot:
        rows, y, split = supplement(rows, raw)
    best, candidates, p, low, high = choose(raw, y, split)
    if not pilot:
        # Set both bounds conservatively across development sources, before opening challenge labels.
        for source in ("DetectRL-X", "MAGE-valid"):
            m = (split == "threshold") & np.array([r["source"] == source for r in rows])
            high = max(high, float(np.quantile(p[m & (y == 0)], 0.99, method="higher")))
            low = min(low, float(np.quantile(p[m & (y == 1)], 0.05, method="lower")))
    masks = {"DetectRL-X": split == "test", "MAGE": split == "external"}
    if not pilot:
        masks["TextSight"] = split == "challenge"
    for field in ("model", "domain"):
        for key in sorted({r[field] for r in rows if r["split"] == "test"}):
            masks[key] = (split == "test") & np.array([r[field] == key for r in rows])
    for label, key in (("Paraphrased AI", "rewrite"), ("Rewritten human", "polish")):
        masks[label] = ((split == "external") & (y == 0)) | (split == key)
    scores = {k: metrics(y[m], p[m], low, high) for k, m in masks.items()}
    comparisons = {
        k: {name: metrics(y[m], expit(v[m]), 0.35, 0.65) for name, v in raw.items()}
        for k, m in list(masks.items())[: 2 if pilot else 3]
    }
    # Controlled mixtures of two equal-weight passages from each held-out pair.
    a = p[masks["DetectRL-X"] & (y == 0)]
    b = p[masks["DetectRL-X"] & (y == 1)]

    def conflict(x, z):
        return int((((x <= low) & (z >= high)) | ((z <= low) & (x >= high))).sum())

    mixed = {
        "pairs": len(a),
        "conflicting": conflict(a, b),
        "human_controls": conflict(a[::2], a[1::2]),
        "ai_controls": conflict(b[::2], b[1::2]),
        "controls_per_class": len(a) // 2,
    }
    report = {
        "version": "1.0",
        "manifest_sha256": sha256(MANIFEST.read_bytes()).hexdigest(),
        "counts": dict(Counter(split.tolist())),
        "weights_sha256": sha256(WEIGHTS.read_bytes()).hexdigest(),
        "selected": best,
        "low": low,
        "high": high,
        "candidates": candidates,
        "style_features": list(STYLE),
        "heldout": scores,
        "individual": comparisons,
        "mixed": mixed,
    }
    if not pilot:
        from .supplement import EXTRA

        report.update(
            version="1.1",
            manifest_sha256=sha256(
                MANIFEST.read_bytes() + EXTRA.read_bytes()
            ).hexdigest(),
        )
        before = json.loads((DEST / "pilot.json").read_text())
        report["pilot"] = {
            k: before["heldout"][k]["accuracy"] for k in ("DetectRL-X", "MAGE")
        }
        report["challenge_sources"] = {}
        for domain in sorted({r["domain"] for r in rows if r["split"] == "challenge"}):
            m = masks["TextSight"] & np.array([r["domain"] == domain for r in rows])
            report["challenge_sources"][domain] = {
                "n": int(m.sum()),
                "label": int(y[m][0]),
                "calls_ai": int((p[m] >= high).sum()),
                "calls_human": int((p[m] <= low).sum()),
            }
    DEST.mkdir(parents=True, exist_ok=True)
    path = DEST / ("pilot.json" if pilot else "evaluation.json")
    path.with_suffix(".pending").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    path.with_suffix(".pending").replace(path)
    for key, s in scores.items():
        print(
            key,
            s["n"],
            round(s["accuracy"], 4),
            s["review"],
            s["false_flags"],
            s["misses"],
        )
    print(low, high, mixed)


if __name__ == "__main__":
    import sys

    rows, y, split = read_data()
    with threadpool_limits(limits=2):
        if "--evaluate-only" not in sys.argv:
            train_signals(rows, y, split)
        if "--fit-only" not in sys.argv:
            evaluate(rows, y, split, pilot=True)
        if "--pilot-only" not in sys.argv:
            evaluate(rows, y, split)
