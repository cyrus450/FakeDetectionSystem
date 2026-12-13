"""Additional diagnostic views of a fixed subset, never counted as new originals."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .image_pilot_variants import stress_probes
from .image_release import FILES, FAMILIES, checked_records, summarize
from .manifest import sha256_file


def main():
    rows = checked_records()
    subset = []
    for family in FAMILIES:
        for label in ("real", "fake"):
            subset.extend([r for r in rows if r.generator_family == family and r.label == label][:8])
    from backend.ai.image.pipeline import image_pipeline
    from backend.ai.image.decision.scorer import POLICY, REVIEW_BELOW
    summary = {"policy": POLICY, "threshold": REVIEW_BELOW, "manifest": {p.name: sha256_file(p) for p in FILES}}
    with TemporaryDirectory() as tmp:
        probes, summary["browser"] = stress_probes(subset, Path(tmp))
        for key, samples in probes.items():
            records = []
            for row in samples:
                report = image_pipeline.analyze(row.path)
                decision = report["decision"]
                if decision["task"] == "fallback" or report["face_analysis"]["status"] != "measured":
                    raise ValueError("Degraded pipeline")
                records.append((row, {**decision, "base": report["ai_detector"]["scores"]["fake"]}))
            summary[key] = summarize(records)
            print(key, summary[key]["n"], summary[key]["routed"]["accuracy"], flush=True)
    Path("reports/image/release-probes.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
