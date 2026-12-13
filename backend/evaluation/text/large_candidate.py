"""Download the DeBERTa candidate. Only retrieve pinned model data, never remote code."""

from backend.ai.config import TEXT_WEIGHTS_DIR

from .prepare import fetch

MODEL = TEXT_WEIGHTS_DIR / "desklib"
BASE = "desklib/ai-text-detector-v1.01/resolve/5fdea974cd4287c61674951ec78803aa274e2fb7"


def install():
    MODEL.mkdir(exist_ok=True, parents=True)
    for name in (
        "config.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "tokenizer.json",
        "spm.model",
        "model.safetensors",
    ):
        fetch((BASE + "/" + name, MODEL / name, None, 1_740_000_000))


if __name__ == "__main__":
    install()
