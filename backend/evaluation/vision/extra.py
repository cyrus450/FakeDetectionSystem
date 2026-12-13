"""A fresh GenImage holdout after the v2 pilot showed misses on older generators."""

from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ..manifest import load_manifest, write_manifest
from ..sample_image_holdout import genimage
from ..sample_image_release import DIRECTORY, FAMILIES
from ..specialist_data import MANIFESTS

HOLDOUT = Path("datasets/vision-extra")


def main():
    HOLDOUT.mkdir(exist_ok=True)
    previous = [r for p in [*MANIFESTS, *sorted(DIRECTORY.glob("*.jsonl"))] for r in load_manifest(p)]
    with requests.Session() as session:
        session.mount(
            "https://",
            HTTPAdapter(
                max_retries=Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
            ),
        )
        for family in FAMILIES:
            target = HOLDOUT / (family + ".jsonl")
            if not target.exists():
                rows = list(genimage(session, previous, families=[family], per_class=40, directory=HOLDOUT))
                write_manifest(rows, target)
            previous.extend(load_manifest(target))


if __name__ == "__main__":
    main()
