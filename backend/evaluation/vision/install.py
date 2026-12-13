"""Bounded download of pinned public research weights. No remote code."""

import hashlib

from backend.ai.config import IMAGE_WEIGHTS_DIR
from backend.evaluation.text.prepare import fetch

MODELS = {
    "swin": (
        "bendavidsteel/openfake-swinv2-base",
        "90837e19c45b9a49af435d35071114ba1448c239",
        "69e90d17644cfd2599af271900168562cec8f102411b0dfa58e1451694ff7f8a",
    ),
    "source": (
        "bendavidsteel/openfake-swinv2-base-attribution-head",
        "000944122ba497638fc88eea671dbe998fe635da",
        "27fc71028c1bdf72b5a1fd72f1f8f0599d3e60e458d8a9a93737b2b2f3d5803e",
    ),
    "guard": (
        "Tamarillo/ai-image-forensics-guard-small",
        "1e158d628cd1a024bea641e0f997b36d453b8bc6",
        "e866d5541996eec223c74305d82cd4d06c9a2f70f92c7ac4c435d566250bab54",
    ),
}
CONFIG_HASHES = {
    "swin/config.json": "83a8a960fb5140e37d0540f5118f3fee3443ad9c06abd196445f669e9cff47ba",
    "swin/preprocessor_config.json": "c4d6f9ee09d17b5b2ffa5f98f894ce7a35d6df4d97fd314808d99be33f06b4c2",
    "guard/config.json": "074481614eaa6a87c523aae1b5e80fac9c1968747755724862d008f9b6343309",
    "guard/preprocessor_config.json": "9b36b57ebaf20f09bf4c22100ccc21877ea6bfe5aead0c00c59f8af8ccefacfc",
    "source/config.json": "f9796b90d807fcda878f00988b9626ba0bd1c1dac4fc104498f80d0061dd5014",
}


def verified(key):
    path = IMAGE_WEIGHTS_DIR / key
    for name, digest in CONFIG_HASHES.items():
        if (
            name.startswith(key + "/")
            and hashlib.sha256((IMAGE_WEIGHTS_DIR / name).read_bytes()).hexdigest() != digest
        ):
            raise ValueError(f"Invalid {key} configuration")
    with (path / "model.safetensors").open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != MODELS[key][2]:
            raise ValueError(f"Invalid {key} checkpoint")
    return path


if __name__ == "__main__":
    for key, (name, rev, _) in MODELS.items():
        path = IMAGE_WEIGHTS_DIR / key
        path.mkdir(exist_ok=True)
        for file in ["config.json", "preprocessor_config.json", "model.safetensors"]:
            if key == "source" and file.startswith("preprocessor"):
                continue
            fetch((f"{name}/resolve/{rev}/{file}", path / file, None, 375000000))
        verified(key)
