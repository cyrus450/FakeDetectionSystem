"""Frozen, local OpenFake and Guard models with open-set source estimation."""

import json
from functools import lru_cache

import cv2
import numpy as np
import torch
from safetensors.torch import load_file
from torch.nn.functional import normalize
from transformers import AutoImageProcessor, AutoModelForImageClassification

from backend.ai.common.device import DEVICE
from backend.ai.common.metadata import ModelMetadata
from backend.ai.common.model_registry import registry
from backend.evaluation.vision.install import MODELS, verified


def register(key, model, arch, classes):
    name, rev, _ = MODELS[key]
    registry.register(
        "vision_" + key,
        model,
        ModelMetadata(
            name,
            rev[:10],
            "image",
            arch,
            "PyTorch",
            "Generator resemblance" if key == "source" else "AI generation",
            "See model card",
            None,
            classes,
            0.75,
            key,
            str(DEVICE) if key != "source" else "cpu",
            "Visual evidence only. Signed AI declarations take priority.",
            name.split("/")[0],
        ),
    )


@lru_cache
def detector(key):
    path = verified(key)
    net = AutoModelForImageClassification.from_pretrained(path, local_files_only=True).eval().to(DEVICE)
    labels = {0: "real", 1: "fake"} if key == "swin" else {0: "artificial", 1: "human"}
    if net.config.id2label != labels:
        raise ValueError("Unexpected detector label order")
    register(key, net, type(net).__name__, list(labels.values()))
    return net, AutoImageProcessor.from_pretrained(path, local_files_only=True)


@lru_cache
def source_head():
    path = verified("source")
    cfg = json.loads((path / "config.json").read_text())
    w = load_file(path / "model.safetensors")
    layers = torch.nn.Sequential(
        torch.nn.Linear(cfg["in_dim"], cfg["emb_dim"]), torch.nn.BatchNorm1d(cfg["emb_dim"])
    )
    layers.load_state_dict({k[5:]: v for k, v in w.items() if k.startswith("head.")})
    register("source", layers, "Cosine similarity", cfg["families"])
    return cfg, layers.eval(), w["family_prototypes"], normalize(w["class_centers"])


def attribution(pooled):
    cfg, project, prototypes, centers = source_head()
    embedding = normalize(project(normalize(pooled.cpu())))
    ranks = embedding @ prototypes.T
    models = (embedding @ centers.T).view(len(embedding), -1, cfg["sub_centers"]).amax(2)
    results = []
    for row, classes in zip(ranks, models):
        a, b = row.topk(2).indices.tolist()
        family = cfg["families"][a]
        name = cfg["classes"][int(classes.argmax())]
        similarity = float(row[a])
        margin = similarity - float(row[b])
        # Conservative refusal when the family and independent center disagree.
        supported = (
            similarity >= cfg["novelty_threshold"]
            and margin >= 0.10
            and cfg["class_to_family"][name] == family
        )
        results.append(
            {
                "family": family if supported else None,
                "candidate": name if supported else None,
                "similarity": similarity,
                "margin": margin,
                "threshold": cfg["novelty_threshold"],
                "families": len(cfg["families"]),
                "centers": len(cfg["classes"]),
            }
        )
    return results


def forensic_features(image):
    # Centre at native resolution. Never use file extension, metadata or filename.
    w, h = image.size
    s = min(w, h, 512)
    crop = image.crop(((w - s) // 2, (h - s) // 2, (w + s) // 2, (h + s) // 2)).convert("L")
    x = np.asarray(crop.resize((max(16, s // 8 * 8),) * 2), dtype=np.float32) / 255
    diff = x - cv2.GaussianBlur(x, (5, 5), 1.0)
    lap = cv2.Laplacian(x, cv2.CV_32F)
    out = [
        float(x.std()),
        float(diff.std()),
        float(lap.std()),
        float(np.mean(abs(lap))),
        float(np.mean(abs(diff))),
    ]
    for axis in (0, 1):
        for n in (1, 2, 4, 8):
            out.append(float(np.mean(diff * np.roll(diff, n, axis)) / (diff.var() + 1e-8)))
    window = np.hanning(len(x))
    power = abs(np.fft.fftshift(np.fft.fft2((x - x.mean()) * np.outer(window, window)))) ** 2
    coord = np.arange(len(x)) - len(x) // 2
    radius = np.hypot(coord[:, None], coord[None, :]) / len(x)
    for a, b in ((0.05, 0.15), (0.15, 0.28), (0.28, 0.38), (0.38, 0.48), (0.48, 0.72)):
        out.append(float(np.log1p(power[(radius >= a) & (radius < b)].mean())))
    blocks = x.reshape(len(x) // 8, 8, -1, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8)
    dct = np.array([cv2.dct(block) for block in blocks])
    for k in (1, 3, 5, 7):
        out.append(float(np.mean(abs(dct[:, k, k]))))
    return out


def regions(image, faces):
    w, h = image.size
    side = min(w, h, 256)
    boxes = []
    if max(w, h) > side:
        for pos in (0.15, 0.5, 0.85):
            x, y = round((w - side) * pos), round((h - side) * pos)
            box = [x, y, x + side, y + side]
            if box not in [p["box"] for p in boxes]:
                boxes.append({"type": "Tile", "box": box})
    if faces.get("faces"):
        fw, fh = faces["coordinate_size"]
        for i, f in sorted(enumerate(faces["faces"], 1), key=lambda it: -it[1]["quality"]["face_height"])[
            :4
        ]:
            l, t, r, b = f["bbox"]
            if min(r - l, b - t) < 32:
                continue
            dx, dy = (r - l) * 0.25, (b - t) * 0.25
            box = [
                max(0, int((l - dx) * w / fw)),
                max(0, int((t - dy) * h / fh)),
                min(w, int((r + dx) * w / fw)),
                min(h, int((b + dy) * h / fh)),
            ]
            if min(box[2] - box[0], box[3] - box[1]) >= 32:
                boxes.append({"type": f"Face {i}", "box": box})
    return boxes


@torch.inference_mode()
def inspect_batch(images, faces):
    net, processor = detector("swin")
    pixels = processor(images=images, return_tensors="pt").pixel_values.to(DEVICE)
    pooled = net.swinv2(pixel_values=pixels).pooler_output
    scores = (net.classifier(pooled) / 2).softmax(-1)[:, 1].tolist()
    sources = attribution(pooled)
    net, processor = detector("guard")
    regions_by_image = [regions(im, f) for im, f in zip(images, faces, strict=True)]
    stack = [
        p for im, boxes in zip(images, regions_by_image) for p in [im] + [im.crop(b["box"]) for b in boxes]
    ]
    values = []
    for i in range(0, len(stack), 16):
        pixels = processor(images=stack[i : i + 16], return_tensors="pt").pixel_values.to(DEVICE)
        values.extend(net(pixel_values=pixels).logits.softmax(-1)[:, 0].tolist())
    if not np.isfinite(scores + values).all():
        raise ValueError("Nonfinite scores")
    it = iter(values)
    result = []
    for im, boxes, s, src in zip(images, regions_by_image, scores, sources):
        global_score = next(it)
        for box in boxes:
            box["score"] = next(it)
        local = [b["score"] for b in boxes if b["type"] == "Tile"]
        result.append(
            {
                "swin": s,
                "guard": global_score,
                "tile_mean": float(np.mean(local)) if local else global_score,
                "regions": boxes,
                "source": src,
                "features": forensic_features(im),
            }
        )
    return result


@torch.inference_mode()
def survey(image):
    """Context windows supplement native tiles. Only the original tiles enter the fitted rule."""
    w, h = image.size
    if min(w, h) < 384:
        return []
    model, processor = detector("guard")
    boxes = []
    for y in range(3):
        for x in range(3):
            cx, cy = (2 * x + 1) * w / 6, (2 * y + 1) * h / 6
            box = [
                max(0, round(cx - w * 0.21)),
                max(0, round(cy - h * 0.21)),
                min(w, round(cx + w * 0.21)),
                min(h, round(cy + h * 0.21)),
            ]
            boxes.append({"type": f"{'ABC'[y]}{x + 1}", "box": box})
    pixels = processor(images=[image.crop(r["box"]) for r in boxes], return_tensors="pt").pixel_values.to(
        DEVICE
    )
    scores = model(pixel_values=pixels).logits.softmax(-1)[:, 0].tolist()
    if not np.isfinite(scores).all():
        raise ValueError("Invalid crop output")
    for region, value in zip(boxes, scores, strict=True):
        region["score"] = value
    return boxes
