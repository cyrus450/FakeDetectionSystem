"""Fit on public development images only. Rebuild audit metrics on frozen holdouts."""

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from backend.ai.config import IMAGE_WEIGHTS_DIR
from backend.ai.image.origin.policy import ROOT, assess, inputs, linear

from .sample import ROOT as DATA


def fit(x, y, c):
    norm = StandardScaler().fit(x)
    lr = LogisticRegression(C=c, class_weight="balanced", max_iter=1000).fit(norm.transform(x), y)
    w = lr.coef_[0] / norm.scale_
    return dict(weights=w.tolist(), bias=float(lr.intercept_[0] - norm.mean_ @ w))


def y(rows):
    return [r["label"] for r in rows]


def train(trainset, validation):
    a, b = train_test_split(trainset, test_size=0.55, stratify=y(trainset), random_state=714)
    res = fit([r["features"] for r in a], y(a), 0.05)
    for r in b + validation:
        r["forensic"] = linear(r["features"], res)
    candidates = []
    for keys in (
        ["swin"],
        ["swin", "guard", "tile_mean"],
        ["swin", "guard", "tile_mean", "forensic", "reference", "generation"],
    ):
        model = fit([inputs(r, keys) for r in b], y(b), 0.5)
        loss = np.mean([(linear(inputs(r, keys), model) - r["label"]) ** 2 for r in validation])
        candidates.append(dict(keys=keys, model=model, brier=float(loss)))
    chosen = min(candidates, key=lambda k: k["brier"])
    cfg = dict(
        **chosen,
        residual=res,
        threshold=0.75,
        development=[len(a), len(b), len(validation)],
        candidates=[dict(keys=c["keys"], brier=c["brier"]) for c in candidates],
    )
    cfg["id"] = hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:12]
    return cfg


def stats(y_true, pred):
    y = np.array(y_true)
    p = np.array(pred)
    q = p >= 0.5
    tp, tn, fp, fn = [int(sum((y == a) & (q == b))) for a, b in ((1, 1), (0, 0), (0, 1), (1, 0))]
    n = len(y)
    return dict(
        accuracy=(tp + tn) / max(1, n),
        precision=tp / max(1, tp + fp),
        recall=tp / max(1, tp + fn),
        specificity=tn / max(1, tn + fp),
        f1=2 * tp / max(1, 2 * tp + fp + fn),
        confusion_matrix=[[tn, fp], [fn, tp]],
        brier=float(np.mean((y - p) ** 2)) if n else None,
        roc_auc=float(roc_auc_score(y, p)) if len(set(y)) > 1 else None,
    )


def benchmark(rows, cfg, name, variant):
    decisions = [assess(r, cfg) for r in rows]
    selected = [(r["label"], d["score"]) for r, d in zip(rows, decisions) if not d["flags"]]
    decided = stats([a for a, b in selected], [b for a, b in selected])
    (tn, fp), (fn, tp) = decided["confusion_matrix"]
    metrics = stats(y(rows), [d["score"] for d in decisions])
    return dict(
        name=name,
        n=len(rows),
        variant=variant,
        metrics=metrics,
        routed=metrics["accuracy"],
        correct=tn + tp,
        false_flags=fp,
        misses=fn,
        reviews=len(rows) - len(selected),
        coverage=len(selected) / len(rows),
        decided=decided,
        reference=stats(y(rows), [r["reference"] for r in rows])["accuracy"],
        candidates={
            k: stats(y(rows), [r[k] for r in rows]) for k in ("swin", "guard", "generation", "tile_mean")
        },
    )


def sources(rows, cfg):
    lookup = json.loads((IMAGE_WEIGHTS_DIR / "source/config.json").read_text())["class_to_family"]
    groups = defaultdict(Counter)
    for r in rows:
        if not r["label"]:
            continue
        d = assess(r, cfg)
        expected = lookup.get(r["generator"])
        src = r["source"]
        guess = (
            src["family"]
            if not d["flags"]
            and d["generation_score"] >= 0.9
            and src["similarity"] >= 0.65
            and src["margin"] >= 0.2
            else None
        )
        g = groups["matched" if expected else "unmapped"]
        g["n"] += 1
        g[
            "abstain"
            if not guess
            else "correct"
            if guess == expected
            else "named_unmapped"
            if expected is None
            else "wrong"
        ] += 1
    return groups


def main():
    groups = defaultdict(list)
    rows = list(map(json.loads, (DATA / "evidence.jsonl").read_text().splitlines()))
    for r in rows:
        groups[r["split"]].append(r)
    print({k: len(v) for k, v in groups.items()})
    if len(rows) != len({r["key"] for r in rows}) + len(groups["jpeg"]) or {
        r["key"] for r in groups["jpeg"]
    } != {r["key"] for r in groups["test"]}:
        raise ValueError("Duplicate samples or missing repeats")
    if len(groups["portrait"]) != 144 or len(groups["genimage"]) != 288 or len(groups["test"]) < 290:
        raise ValueError("Incomplete cache")
    add, check = train_test_split(
        groups["genimage"], test_size=96, stratify=y(groups["genimage"]), random_state=711
    )
    cfg = train(groups["train"] + add, groups["validation"] + check)
    if len(groups["fresh"]) != 240:
        raise ValueError("Fresh independent GenImage set required")
    cohorts = [
        benchmark(groups[k], cfg, n, "JPEG 80" if k == "jpeg" else "Original")
        for k, n in [
            ("test", "OpenFake"),
            ("fresh", "GenImage"),
            ("portrait", "SegDeep"),
            ("jpeg", "OpenFake"),
        ]
    ]
    breakdown = {
        g: benchmark([r for r in groups["test"] if r["generator"] == g], cfg, g, "Original")
        for g in sorted(set(r["generator"] for r in groups["test"]))
    }
    results = dict(
        policy=cfg,
        benchmarks=cohorts,
        source={k: sources(groups[k], cfg) for k in ("source", "test")},
        by_source=breakdown,
        manifest=hashlib.sha256(
            json.dumps([(r["key"], r["split"], r["label"]) for r in rows]).encode()
        ).hexdigest(),
    )
    print(cfg["candidates"], results["source"])
    for b in cohorts:
        print(
            b["variant"],
            b["name"],
            *[b[k] for k in ("n", "routed", "reference", "reviews", "correct", "false_flags", "misses")],
        )
    for file, data in [(ROOT / "policy.json", cfg), (Path("reports/image/v2.json"), results)]:
        file.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
