"""Shared labels, values and methodological notes for web, JSON and PDF readers."""

import json
import logging
from pathlib import Path

from ..decision.scorer import POLICY, REVIEW_BELOW

READINGS = {
    "Recompression": [
        (
            "ela",
            "compression_quality",
            "JPEG quality",
            "Quality setting used for one controlled resave. The original export setting is unknown.",
        ),
        (
            "ela",
            "max_difference",
            "Largest change",
            "Maximum change in any RGB channel on a 0–255 scale. Fine edges can change even on an untouched photograph.",
        ),
    ],
    "Residual detail": [
        (
            "noise",
            "mean_noise",
            "Mean residual",
            "Average absolute brightness difference after a 5 × 5 Gaussian blur. Texture and sensor noise both contribute.",
        ),
        (
            "noise",
            "median_noise",
            "Median residual",
            "Half the pixels differ from the blurred copy by this amount or less.",
        ),
        (
            "noise",
            "std_noise",
            "Residual spread",
            "Standard deviation of the differences. Strong edges beside smooth surfaces can increase this value.",
        ),
        (
            "noise",
            "max_noise",
            "Peak residual",
            "Largest difference from the blurred copy, measured in grey levels out of 255.",
        ),
        (
            "noise",
            "high_noise_ratio",
            "Strong residuals",
            "Share of pixels differing by more than 25 grey levels. Outlines and lettering often contribute.",
        ),
    ],
    "JPEG block boundaries": [
        (
            "jpeg",
            "jpeg_artifact_score",
            "Mean boundary step",
            "Average jump in brightness across the available 8-pixel grid directions. JPEG compression alone can cause steps.",
        ),
        (
            "jpeg",
            "vertical_block_score",
            "Vertical step",
            "Mean left-to-right difference at block boundaries, in grey levels.",
        ),
        (
            "jpeg",
            "horizontal_block_score",
            "Horizontal step",
            "Mean top-to-bottom difference at block boundaries, in grey levels.",
        ),
        (
            "jpeg",
            "vertical_std",
            "Vertical spread",
            "Variation in the mean step between vertical boundaries. Scene structure can cause uneven values.",
        ),
        (
            "jpeg",
            "horizontal_std",
            "Horizontal spread",
            "Variation in the mean step between horizontal boundaries. Repeated patterns can increase it.",
        ),
    ],
    "Frequency and texture": [
        (
            "spatial",
            "fft_high_frequency_fraction",
            "FFT fine detail",
            "Fourier energy at or above 0.25 cycles per pixel after removing the mean. Resizing can suppress high frequencies.",
        ),
        (
            "spatial",
            "dct_high_frequency_fraction",
            "DCT fine detail",
            "Share of nonconstant cosine energy at the same cutoff. Compression can remove fine detail.",
        ),
        (
            "spatial",
            "lbp_entropy_bits",
            "Texture diversity",
            "Entropy of eight-neighbour local binary patterns in bits. Diverse surfaces tend to produce more patterns.",
        ),
        (
            "spatial",
            "edge_fraction",
            "Edge coverage",
            "Share of pixels flagged by a Canny edge detector at thresholds 50 and 150. Textured scenes have more edges.",
        ),
        (
            "spatial",
            "laplacian_variance",
            "Focus and detail",
            "Variance of the Laplacian. Smooth subjects or blur reduce it. Sharpening or noise can increase it.",
        ),
    ],
    "Exposure": [
        (
            "spatial",
            "tile_luminance_range",
            "Regional contrast",
            "Difference between the brightest and darkest tile means on a grid up to 3 × 3. Uneven light is common outdoors.",
        ),
        (
            "spatial",
            "dark_pixel_fraction",
            "Dark pixels",
            "Share of pixels below 32 out of 255 in brightness. Darkness alone cannot verify shadow direction or consistency.",
        ),
    ],
}

MAPS = {
    "original": (
        "Oriented preview",
        "Downsampled view of the full frame after EXIF rotation. Use the source file for pixel-level inspection.",
    ),
    "sensitivity": (
        "Model sensitivity",
        "Light pixels have larger absolute input gradients for the active model at 224 × 224. Scaled to the 99th percentile. This cannot locate an edit.",
    ),
    "ela": (
        "Recompression differences",
        "Bright areas changed more in a quality-90 JPEG copy of the original crop. The display stretches the strongest difference to white.",
    ),
    "noise": (
        "Residual detail",
        "Absolute differences from a blurred crop, stretched for visibility. Outlines, text, sensor noise and grain can all appear bright.",
    ),
    "faces": (
        "Face locations",
        "Teal outlines mark detections. Gold dots show estimated landmarks on the oriented frame. The detector estimates location only.",
    ),
}

FACE_FIELDS = {
    "quality": [
        ("face_width", "Crop width", "px"),
        ("face_height", "Crop height", "px"),
        ("resolution", "Crop area", "px²"),
        ("brightness", "Mean brightness", "/ 255"),
        ("contrast", "Brightness deviation", ""),
        ("blur", "Laplacian variance", ""),
        ("sharpness", "Mean Sobel strength", ""),
    ],
    "geometry": [
        ("face_width", "Box width", "px"),
        ("face_height", "Box height", "px"),
        ("aspect_ratio", "Width / height", ""),
        ("eye_distance", "Eye separation", "px"),
        ("mouth_width", "Mouth width", "px"),
        ("eye_to_nose", "Eyes to nose", "px"),
        ("nose_to_mouth", "Nose to mouth", "px"),
    ],
}


def benchmark():
    directory = Path(__file__).resolve().parents[4] / "reports/image"
    try:
        data = json.loads((directory / "release.json").read_text())
        if data["policy"] != POLICY or data["threshold"] != REVIEW_BELOW or "jpeg80_256" not in data:
            return []
        cohorts = [("Original", data["native"]), ("JPEG 80", data["jpeg80_256"])]
        path = directory / "release-probes.json"
        if path.is_file():
            probes = json.loads(path.read_text())
            if all(probes[key] == data[key] for key in ("manifest", "threshold", "policy")):
                cohorts.append(
                    (
                        "Stress tests",
                        {"Screenshot": probes["screenshot"], "Copy-move": probes["copy_move_vs_control"]},
                    )
                )
        results = []
        for variant, cases in cohorts:
            for name, stats in cases.items():
                if name == "latency_ms_p50_p95":
                    continue
                tn = fp = fn = tp = 0
                if stats["decided"]:
                    (tn, fp), (fn, tp) = stats["decided"]["confusion_matrix"]
                results.append(
                    {
                        "variant": variant,
                        "name": name.replace("stable_diffusion_v_1_5", "SD 1.5"),
                        "n": stats["n"],
                        "reference": stats["reference"]["accuracy"],
                        "routed": stats["routed"]["accuracy"],
                        "reviews": stats["review"],
                        "correct": tn + tp,
                        "false_flags": fp,
                        "misses": fn,
                        "metrics": stats["routed"],
                    }
                )
        return results
    except FileNotFoundError:
        return []
    except (ValueError, KeyError, OSError, TypeError, AttributeError):
        logging.getLogger(__name__).warning("Evaluation could not be verified", exc_info=True)
        return []


def describe(report, verified):
    groups = []
    for name, fields in READINGS.items():
        readings = []
        for section, key, title, detail in fields:
            value = report[section][key]
            if value is None:
                display = (
                    "Non-JPEG"
                    if section == "jpeg" and report["jpeg"]["status"] == "not_applicable"
                    else "Unavailable"
                )
            elif key.endswith(("_fraction", "_ratio")):
                display = f"{value:.2%}"
            else:
                display = f"{value:,.3f}".rstrip("0").rstrip(".")
            readings.append({"title": title, "value": display, "detail": detail})
        groups.append({"name": name, "readings": readings})
    for face in report["face_analysis"]["faces"]:
        face["readings"] = [
            {"title": label, "value": f"{face[group][key]:,.2f} {unit}".strip()}
            for group, fields in FACE_FIELDS.items()
            for key, label, unit in fields
            if key in face[group]
        ]
    decision = report["decision"]
    task = decision["task"]
    models = [
        {
            "title": "SigLIP reference",
            "score": report["ai_detector"]["scores"]["fake"],
            "detail": "Original checkpoint. This provides a comparison with the specialist scores.",
        }
    ]
    for key, score in report["specialists"]["scores"].items():
        layer = report["specialists"]["layers"][key]
        purpose = "generated scenes" if key == "generation" else "facial edits"
        models.append(
            {
                "title": key.title() + " specialist",
                "score": score,
                "detail": f"Raw score for {purpose} from a linear classifier using layer {layer} patch means and standard deviations.",
            }
        )
    method = (
        "The verified specialist was unavailable. Treat the reference score as provisional."
        if task == "fallback"
        else f"The {task} score uses a logistic adjustment fitted on {POLICY[task]['originals']} earlier images "
        "and their recompressed copies. Grouped validation compared the raw, adjusted and combined scores. "
        "The adjusted specialist had the lowest class-balanced squared error. The reference score has no vote."
    )
    verified = verified and task != "fallback" and report["face_analysis"]["status"] == "measured"
    results = benchmark() if verified and "origin" not in report else []
    if report.get("origin") and not report.get("visual_analysis"):
        results = []
    weak = next((b for b in results if b["name"] == "SD 1.5" and b["variant"] == "Original"), None)
    caution = ""
    if weak:
        caution = (
            f"On {weak['n']} Stable Diffusion 1.5 test files including genuine controls, binary accuracy was "
            f"{weak['routed']:.1%} before review. The system often missed generated images in this group."
        )
    report["evidence"] = {
        "caution": caution,
        "measurements": groups,
        "models": models,
        "method": method,
        "maps": [
            {"key": k, "title": name, "detail": note}
            for k, (name, note) in MAPS.items()
            if k in report["visuals"]["files"]
        ],
        "face_note": (
            "The location score measures face detection only. The crop uses whole pixels clipped to the frame. "
            "Box and landmark coordinates use the oriented preview grid. Higher Laplacian variance and Sobel strength "
            "can reflect focus, texture or noise. Pose affects distances. Eye and mouth distances to the nose average both sides."
        ),
        "benchmarks": results,
        "stress_note": (
            "These probes reuse 48 GenImage files in browser screenshots and compare 24 photographic controls "
            "with copies containing a duplicated patch. They test rendering and local edits separately."
        ),
        "metrics_note": (
            "The positive class is fake. Precision measures how often a fake prediction was correct. "
            "Recall counts fakes detected. Specificity counts real images correctly recognized. "
            "F1 combines precision and recall using their harmonic mean. AUC measures how well scores "
            "rank fake images above real ones across cutoffs."
        ),
        "benchmark_note": (
            "432 held-out originals from GenImage and SegDeep. The three generator rows subdivide Generation. "
            "Both face tests reuse the same 48 genuine portraits. JPEG 80 repeats the same images at 256 × 256. "
            "Sources overlap development data and file formats may give clues. These small tests cannot predict the accuracy of a new upload."
        ),
    }
    if v := report.get("visual_analysis"):
        from ..origin.policy import policy

        cfg = policy()
        evidence = report["evidence"]
        for row in evidence["maps"]:
            if row["key"] == "sensitivity":
                row["detail"] = row["detail"].replace("active model", "SigLIP specialist alone")
        extras = [
            (
                "OpenFake SwinV2",
                "swin",
                "Whole frame at 256 px. A transformer trained on multiple generators. Logits divided by two.",
            ),
            (
                "Guard",
                "guard",
                "Independent full-frame artificial-image score. Conflicting evidence can trigger review.",
            ),
            (
                "Native tiles",
                "tile_mean",
                "Mean Guard score on up to three unscaled crops. Uses full-frame Guard if no crops fit.",
            ),
            (
                "Residual model",
                "forensic",
                f"{cfg['residual_type']} classifier on 22 features including residual correlations, frequency bands and block cosine coefficients.",
            ),
            (
                "Generation blend",
                "generation_score",
                "Nonnegative logistic blend selected on validation data.",
            ),
            (
                "Portrait adjusted",
                "portrait_score",
                "Separate facial editing estimate fitted on portraits and photographic controls.",
            ),
        ]
        models.extend(
            {"title": title, "score": v[key], "detail": detail}
            for title, key, detail in extras
            if v[key] is not None
        )
        sizes = cfg["sizes"]
        evidence["method"] = (
            f"Vision V3 fit the generation blend on {sizes['fit']} files, compared calibration on {sizes['calibration']} and selected it on {sizes['validation']} others. "
            f"Selection minimized Brier error averaged across source and class groups. The chosen calibration was {cfg['calibration']}. The face model used {sizes['face']} labeled examples. "
            f"The {cfg['residual_type'].lower()} check uses 22 measurements and {sizes['residual']} separate training images. "
            f"The face check applies to the remaining photographic share. An automatic V2 contradiction triggers review. After a V2 abstention, a photo requires a synthetic or edited score below {cfg['corroboration_limit']:.2%}. Trusted AI declarations take priority."
            + (
                " Account calibration applied after blending. Published metrics cover the base policy."
                if v["adjusted"]
                else ""
            )
        )
        evidence["calculation"] = (
            f"Convert each score p to ln(p / (1 - p)), clipped to ±{cfg['logit_limit']}. Multiply by the learned weight and add the intercept. "
            "The logistic function 1 / (1 + exp(-sum)) maps this total to a score. All weights are nonnegative. Temperature adjustments are included in the weights. "
            "Any isotonic mapping follows this step. Generation plus (1 - generation) times the face score gives the combined visual score before account calibration."
        )
        evidence["benchmarks"] = []
        evidence["caution"] = (
            "These results measure samples. They cannot establish accuracy on a new upload. Some public data may overlap with upstream model training."
        )
        evidence["benchmark_note"] = (
            "OpenFake final was scored after model selection. New and prior rows were inspected during development. JPEG 80 reuses the OpenFake images at 384 × 384. "
            "The table evaluates pixels alone, excluding metadata, signatures and personal adjustments. GenImage covers generation, SegDeep covers facial editing."
        )
        try:
            data = json.loads((Path(__file__).resolve().parents[4] / "reports/image/v3.json").read_text())
            if verified and data["policy"] == cfg:
                evidence["benchmarks"] = data["benchmarks"]
                evidence["phone_tests"] = {
                    k: data["comparisons"][k] for k in ("phone_test", "flower", "camera_test")
                }
                evidence["device_tests"] = data["devices"]
                evidence["validation"] = data["selection"]
                evidence["residual_comparison"] = cfg["residual_comparison"]
                evidence["selected"] = cfg["selected"]
                evidence["attribution_tests"] = data["source"]
                known = data["source"]["source"]["matched"]
                unknown = data["source"]["test"]["unmapped"]
                evidence["source_note"] = (
                    f"On {known['n']} covered examples, the system issued {known['n'] - known['abstain']} estimates and got {known.get('correct', 0)} right. "
                    f"It withheld a guess for {unknown['abstain']} of {unknown['n']} samples with unmapped model names. An unmapped version may still belong to a known family."
                )
        except (OSError, ValueError, KeyError):
            logging.getLogger(__name__).warning("No matching V3 evaluation")
