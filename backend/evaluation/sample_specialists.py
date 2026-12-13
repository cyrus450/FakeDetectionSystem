"""Fresh generator test and disjoint portrait blocks for the specialist experiment."""

from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .manifest import load_manifest, write_manifest
from .sample_image_holdout import PILOT, ROOT, genimage, portraits

DIRECTORY = Path("datasets/image-specialists")
NEW_GENERATOR = "stable_diffusion_v_1_4"
FACE_BLOCKS = (1240, 2510, 4920, 6680, 1740, 3570, 5850, 8450)


def main():
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    previous = load_manifest(PILOT) + load_manifest(ROOT / "generators.jsonl")
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=Retry(
            total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))))
        for name, samples in (
            ("generation", genimage(session, previous, families=(NEW_GENERATOR,),
                                    per_class=96, directory=DIRECTORY)),
            ("faces", portraits(session, starts=FACE_BLOCKS, directory=DIRECTORY)),
        ):
            manifest = DIRECTORY / f"{name}.jsonl"
            if not manifest.exists():
                records = list(samples)
                expected = 192 if name == "generation" else 384
                if len(records) != expected:
                    raise ValueError(f"Incomplete {name} sample")
                pending = manifest.with_suffix(".pending.jsonl")
                write_manifest(records, pending)
                pending.replace(manifest)


if __name__ == "__main__":
    main()
