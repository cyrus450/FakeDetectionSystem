"""Read-only setup checks. No accounts, uploads or model downloads are created."""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path


def database():
    from sqlalchemy import inspect

    from backend.database.init_db import Base, engine

    missing = set(Base.metadata.tables) - set(inspect(engine).get_table_names())
    if missing:
        raise ValueError("Missing tables " + ", ".join(sorted(missing)))


def image():
    from backend.ai.config import IMAGE_WEIGHTS_DIR
    from backend.ai.image.origin.policy import policy
    from backend.ai.image.origin.provenance import ANCHORS
    from backend.ai.image.specialists import configured_heads

    if len(configured_heads(IMAGE_WEIGHTS_DIR / "deepfake_detector_v1")) != 2:
        raise ValueError("Check LFS, specialist coefficients and IMAGE_SPECIALISTS")
    if policy() != json.loads(Path("reports/image/v3.json").read_text())["policy"]:
        raise ValueError("Mismatched V3 policy and evaluation")
    if hashlib.sha256(Path("backend/ai/image/origin/trust.pem").read_bytes()).hexdigest() != ANCHORS:
        raise ValueError("C2PA trust file mismatch")
    return policy()["id"]


def vision():
    from backend.evaluation.vision.install import MODELS, verified

    for name in MODELS:
        verified(name)


def faces():
    from scripts.install_faces import verify

    verify()


def language():
    from backend.ai.text.calibration import assets
    from backend.ai.text.encoders import load_encoder

    release, _ = assets()
    for key in ("roberta", "e5", "desklib"):
        load_encoder(key)
    return release["version"]


def api(base):
    import requests

    info = requests.get(base + "/openapi.json", timeout=8)
    info.raise_for_status()
    paths = info.json()["paths"]
    for path in ("/auth/login", "/auth/forgot-password", "/auth/reset-password",
                 "/detect/image", "/detect/text", "/history/", "/models/"):
        if path not in paths:
            raise ValueError(f"Missing {path}")
    response = requests.get(base + "/auth/me", timeout=8)
    if response.status_code != 401:
        raise ValueError("Expected HTTP 401 for an anonymous profile request")
    return "OpenAPI and authentication"


def frontend(url):
    import requests

    requests.get(url + "/upload/image", timeout=30).raise_for_status()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Also check the API and web UI")
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--web", default="http://127.0.0.1:3000")
    parser.add_argument(
        "--load-text", action="store_true", help="Load all local English encoders into memory"
    )
    args = parser.parse_args()
    os.environ["HF_HUB_OFFLINE"] = "1"
    tasks = [
        (
            "Database schema",
            database,
            "Check pg_isready and DATABASE_URL, then python -m backend.database.init_db",
        ),
        ("Image release", image, "git lfs pull && git lfs fsck. Check the V3 files in docs/operations.md"),
        ("Vision checkpoints", vision, "python -m backend.evaluation.vision.install"),
        ("Face models", faces, "python -m scripts.install_faces"),
        ("Text release", text_files, "python -m backend.evaluation.text.install"),
    ]
    if args.load_text:
        tasks.append(("Text encoders", language, "python -m backend.evaluation.text.install"))
    if args.live:
        tasks.extend(
            [
                (
                    "API",
                    lambda: api(args.api.rstrip("/")),
                    "Start Uvicorn or pass --api with the running URL",
                ),
                (
                    "Web UI",
                    lambda: frontend(args.web.rstrip("/")),
                    "Start Next.js or pass --web with the running URL",
                ),
            ]
        )
    failed = 0
    for title, fn, repair in tasks:
        try:
            result = fn()
            print(f"OK    {title}", result or "")
        except Exception as exc:
            failed += 1
            # Avoid logging connection strings or credentials.
            detail = (
                str(exc)
                if isinstance(exc, (ValueError, FileNotFoundError, ImportError))
                else type(exc).__name__
            )
            print(f"FAIL  {title} ({detail})\n      {repair}", file=sys.stderr)
    return int(bool(failed))


def text_files():
    from backend.ai.config import TEXT_WEIGHTS_DIR
    from backend.ai.text.calibration import assets

    release, _ = assets()
    for name in ("e5", "desklib"):
        for part in ("model.safetensors", "config.json", "tokenizer.json"):
            file = TEXT_WEIGHTS_DIR / name / part
            if not file.is_file():
                raise FileNotFoundError(file)
    return release["version"]


if __name__ == "__main__":
    raise SystemExit(main())
