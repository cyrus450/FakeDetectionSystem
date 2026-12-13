"""Collect previously unused images for final checks, excluding all earlier samples."""

from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .manifest import load_manifest, write_manifest
from .sample_image_holdout import genimage, portraits
from .specialist_data import MANIFESTS

DIRECTORY = Path("datasets/image-release")
FAMILIES = ("ADM", "VQDM", "stable_diffusion_v_1_5")


def main():
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    previous = [r for path in MANIFESTS for r in load_manifest(path)]
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=Retry(
            total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))))
        streams = {
            "portrait": portraits(session, starts=(350, 3110, 7310), directory=DIRECTORY),
            **{family: genimage(session, previous, families=(family,), per_class=48,
                                directory=DIRECTORY) for family in FAMILIES},
        }
        for key, samples in streams.items():
            path = DIRECTORY / f"{key}.jsonl"
            if not path.exists():
                pending = path.with_suffix(".pending.jsonl")
                write_manifest(list(samples), pending)
                pending.replace(path)
            previous.extend(load_manifest(path))


if __name__ == "__main__":
    main()
