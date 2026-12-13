"""Fit and compare public-data candidates, then audit the frozen decision pipeline."""

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit
from sklearn.ensemble import (
    ExtraTreesClassifier,
    GradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.isotonic import IsotonicRegression
from sklearn.utils.class_weight import compute_sample_weight

from backend.ai.image.origin.policy import (
    ROOT,
    assess,
    dominant,
    inputs,
    legacy_policy,
    residual_score,
)

from .train import DATA, benchmark, fit, sources, train_test_split, y
from .v3_data import ROOT as NEW


def constrained(x, labels, penalty, domains=None):
    x, y = np.asarray(x), np.asarray(labels)
    weight = compute_sample_weight("balanced", y)
    if domains is not None:
        # Divide each class's training weight equally among data sources.
        for label in (0, 1):
            idx = y == label
            weight[idx] *= compute_sample_weight("balanced", np.asarray(domains)[idx])
    scale = np.maximum(0.1, x.std(0))
    design = np.column_stack((x / scale, np.ones(len(x))))

    def objective(beta):
        z = design @ beta
        loss = (np.logaddexp(0, z) - y * z) @ weight + penalty * np.square(beta[:-1]).sum() / 2
        derivative = design.T @ ((expit(z) - y) * weight) + penalty * np.r_[beta[:-1], 0]
        return loss, derivative

    out = minimize(
        objective,
        np.zeros(design.shape[1]),
        jac=True,
        method="L-BFGS-B",
        bounds=[(0, None)] * len(scale) + [(None, None)],
    )
    if not out.success:
        raise ValueError(out.message)
    return {"weights": (out.x[:-1] / scale).tolist(), "bias": float(out.x[-1])}


def ece(labels, scores):
    p = np.array(scores)
    y = np.array(labels)
    bin_ids = np.minimum(9, (p * 10).astype(int))
    return float(sum(abs((p - y)[bin_ids == k].sum()) for k in range(10)) / len(y))


def load():
    groups = defaultdict(list)
    seen = {}
    for file in [
        DATA / "evidence.jsonl",
        NEW / "features.jsonl",
        NEW / "flowers.jsonl",
        NEW / "cameras.jsonl",
    ]:
        if not file.is_file():
            continue
        for r in map(json.loads, file.read_text().splitlines()):
            key = r.get("group", r["key"])
            part = r["split"]
            if part not in ("jpeg", "of_jpeg") and seen.setdefault(key, part) != part:
                raise ValueError(f"Source reused in {part}")
            groups[part].append(r)
    return groups


def prepare(g):
    # Respect the original residual classifier's training partition.
    add, check = train_test_split(g["genimage"], test_size=96, stratify=y(g["genimage"]), random_state=711)
    base = g["train"] + add
    support, blend = train_test_split(base, test_size=0.55, stratify=y(base), random_state=714)
    support += g["camera_train"] + g["phone_train"][:110]
    train = blend + g["of_train"] + g["phone_train"][110:] + [r for r in g["face_train"] if r["label"] == 0]
    valid = (
        g["validation"]
        + check
        + g["of_validation"]
        + g["phone_val"]
        + [r for r in g["face_val"] if r["label"] == 0]
    )
    calibrate, choose = train_test_split(valid, test_size=0.52, stratify=y(valid), random_state=54)
    return train, calibrate, choose + g["camera_val"], support


def v2_guard():
    cfg = legacy_policy()
    return {k: cfg[k] for k in ("keys", "model", "threshold", "residual")}


def portable_forest(cls, support):
    tree = cls(n_estimators=80, random_state=54, max_depth=5, min_samples_leaf=3)
    X = [r["features"] for r in support]
    tree.fit(X, y(support), sample_weight=compute_sample_weight("balanced", y(support)))
    forest = []
    for estimator in tree.estimators_:
        t = estimator.tree_
        nodes = []
        for i in range(t.node_count):
            if t.children_left[i] == -1:
                nodes.append([float(t.value[i, 0, 1] / t.value[i, 0].sum())])
            else:
                nodes.append(
                    [
                        int(t.feature[i]),
                        float(t.threshold[i]),
                        int(t.children_left[i]),
                        int(t.children_right[i]),
                    ]
                )
        forest.append(nodes)
    params = dict(forest=forest)
    np.testing.assert_allclose(
        tree.predict_proba(X)[:, 1], [residual_score(x, params) for x in X], atol=1e-10
    )
    return params


def train(g):
    train, cal, select, support = prepare(g)
    candidates = []
    summary = []
    for name, residual in [
        ("Logistic", fit([r["features"] for r in support], y(support), 10)),
        ("Extra trees", portable_forest(ExtraTreesClassifier, support)),
        ("Random forest", portable_forest(RandomForestClassifier, support)),
    ]:
        for r in train + cal + select:
            r["forensic"] = residual_score(r["features"], residual)
        cfg, scores = blend(g, train, cal, select, residual, name, len(support))
        loss = min(x["macro_brier"] for x in scores if x["automatic_eligible"])
        candidates.append((loss, cfg, scores))
        summary.append(dict(model=name, macro_brier=loss))
    _, cfg, scores = min(candidates, key=lambda v: v[0])
    cfg["residual_comparison"] = summary
    # For a photo that V2 would have withheld, require stronger corroboration.
    # No generated calibration example rejected by V2 may be newly accepted.
    conflicts = [assess(r, cfg)["score"] for r in cal if r["label"] and assess(r, legacy_policy())["flags"]]
    cfg["corroboration_limit"] = min([1 - cfg["threshold"], *conflicts])
    cfg["id"] = hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:12]
    return cfg, scores


def blend(g, train, cal, select, residual, name, n):
    scores = []
    choices = []

    def evaluate(name, p, allowed, **fields):
        labels = y(select)
        loss = float(np.mean((p - labels) ** 2))
        strata = defaultdict(list)
        for r, error in zip(select, (p - labels) ** 2, strict=True):
            strata[r["split"], r["label"]].append(float(error))
        macro = float(np.mean([np.mean(nums) for nums in strata.values()]))
        entry = dict(
            name=name, brier=loss, macro_brier=macro, ece=ece(labels, p), automatic_eligible=allowed
        )
        scores.append(entry)
        if allowed:
            choices.append((macro, {**fields, "selected": name}))

    keys = legacy_policy()["keys"]
    x = np.array([inputs(r, keys) for r in train])
    sel = np.array([inputs(r, keys) for r in select])
    cx = np.array([inputs(r, keys) for r in cal])
    for k in ("swin", "guard", "reference", "generation"):
        evaluate(k, np.array([r[k] for r in select]), False)
    # Comparison only. Promotion requires monotonic directions and additive explanations.
    booster = GradientBoostingClassifier(n_estimators=70, max_depth=2, learning_rate=0.06, random_state=714)
    booster.fit(x, y(train), sample_weight=compute_sample_weight("balanced", y(train)))
    evaluate("gradient boosting", booster.predict_proba(sel)[:, 1], False)
    raw = fit(x, y(train), 0.5)
    evaluate("unconstrained logistic", expit(sel @ raw["weights"] + raw["bias"]), False)
    for weighting in ("balanced", "domain"):
        domains = [r["split"] for r in train] if weighting == "domain" else None
        for limit in (3, 6):
            for c in (0.25, 2, 10):
                model = constrained(x.clip(-limit, limit), y(train), c, domains)
                raw_c = cx.clip(-limit, limit) @ model["weights"] + model["bias"]
                raw_s = sel.clip(-limit, limit) @ model["weights"] + model["bias"]
                t = float(
                    minimize_scalar(
                        lambda t: float(np.mean(np.logaddexp(0, raw_c / t) - np.array(y(cal)) * raw_c / t)),
                        bounds=(0.35, 4),
                        method="bounded",
                    ).x
                )
                iso = IsotonicRegression(out_of_bounds="clip", y_min=0.01, y_max=0.99).fit(
                    expit(raw_c), y(cal)
                )
                for mode in ("raw", "temperature", "isotonic"):
                    temperature = t if mode == "temperature" else 1.0
                    vals = expit(raw_s / temperature)
                    params = dict(
                        logit_limit=limit,
                        model=dict(
                            weights=[v / temperature for v in model["weights"]],
                            bias=model["bias"] / temperature,
                        ),
                        calibration=mode,
                        temperature=temperature,
                    )
                    if mode == "isotonic":
                        vals = iso.predict(vals)
                        params["isotonic"] = dict(
                            x=iso.X_thresholds_.tolist(), y=iso.y_thresholds_.tolist()
                        )
                    evaluate(f"{weighting} / clip {limit} / penalty {c} / {mode}", vals, True, **params)
    _, best = min(choices, key=lambda c: c[0])
    # Edits are a distinct task. Train only on face-labelled data and photographic controls.
    faces = [r for r in g["face_train"] if dominant(r["heights"])]
    faces.extend(
        r for r in train if r["label"] == 0 and r["split"] != "face_train" and dominant(r["heights"])
    )
    face_model = constrained([inputs(r, ["portrait"]) for r in faces], y(faces), 2)
    cfg = dict(
        version="3.0",
        review_rule="v2_automatic_or_disputed_calibration",
        legacy_guard=v2_guard(),
        keys=keys,
        residual=residual,
        residual_type=name,
        face_model=face_model,
        threshold=0.75,
        development=[n, len(train), len(cal) + len(select)],
        sizes=dict(
            residual=n, fit=len(train), calibration=len(cal), validation=len(select), face=len(faces)
        ),
        **best,
    )
    return cfg, scores


def metrics(rows, cfg):
    decisions = [assess(r, cfg) for r in rows]
    counts = Counter()
    for r, d in zip(rows, decisions):
        counts[
            ("synthetic" if r["label"] else "photo")
            + ("_review" if d["flags"] else "_flagged" if d["score"] >= 0.5 else "_accepted")
        ] += 1
    p = [d["score"] for d in decisions]
    return dict(
        n=len(rows),
        counts=dict(counts),
        ece=ece(y(rows), p),
        brier=float(np.mean((np.array(p) - y(rows)) ** 2)),
    )


def main():
    g = load()
    print({k: len(v) for k, v in g.items()})
    for split, n in [
        ("test", 296),
        ("portrait", 144),
        ("fresh", 240),
        ("genimage", 288),
        ("phone_train", 190),
        ("phone_test", 110),
        ("of_train", 145),
        ("of_validation", 60),
        ("of_test", 270),
        ("of_audit", 270),
        ("of_jpeg", 270),
        ("face_train", 140),
        ("face_test", 90),
        ("flower", 80),
        ("camera_train", 190),
        ("camera_val", 18),
        ("camera_test", 170),
    ]:
        if len(g[split]) < n:
            raise ValueError(f"Incomplete {split}")
    cfg, candidates = train(g)
    print(cfg["selected"], cfg["sizes"], cfg["model"], cfg["face_model"])
    v2 = legacy_policy()
    comparisons = {}
    tables = []
    for key, name in [
        ("of_audit", "OpenFake final"),
        ("of_test", "OpenFake new"),
        ("face_test", "SegDeep new"),
        ("test", "OpenFake prior"),
        ("fresh", "GenImage prior"),
        ("portrait", "SegDeep prior"),
        ("of_jpeg", "OpenFake new"),
        ("jpeg", "OpenFake prior"),
        ("phone_test", "SCIMD phones"),
        ("flower", "Flower set A"),
        ("camera_test", "LICAM"),
    ]:
        rows = g[key]
        m = comparisons[key] = {k: metrics(rows, v) for k, v in [("v2", v2), ("v3", cfg)]}
        print(key, *(m[v]["counts"] for v in m))
        if key in ("phone_test", "flower", "camera_test"):
            continue
        b = benchmark(rows, cfg, name, "JPEG 80" if "jpeg" in key else "Original")
        b.update(
            reference=benchmark(rows, v2, name, "")["routed"],
            ece=m["v3"]["ece"],
            brier=m["v3"]["brier"],
            counts=m["v3"]["counts"],
        )
        b.pop("candidates")
        tables.append(b)
    result = dict(
        policy=cfg,
        selection=candidates,
        benchmarks=tables,
        comparisons=comparisons,
        source={k: sources(g[k], cfg) for k in ["source", "test", "of_test", "of_audit"]},
        devices={
            device: metrics([r for r in g["phone_test"] if r["generator"] == device], cfg)
            for device in sorted({r["generator"] for r in g["phone_test"]})
        },
        by_generator={
            model: metrics([r for r in g["of_test"] if r["generator"] == model], cfg)
            for model in sorted({r["generator"] for r in g["of_test"]})
        },
        manifest=hashlib.sha256(
            json.dumps(sorted((r["split"], r["key"], r["label"]) for a in g.values() for r in a)).encode()
        ).hexdigest(),
    )
    for path, value in [(ROOT / "v3.json", cfg), (Path("reports/image/v3.json"), result)]:
        path.with_suffix(".tmp").write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
        path.with_suffix(".tmp").replace(path)


if __name__ == "__main__":
    main()
