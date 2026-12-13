"""Expose the actual HC3 reference checkpoint and device."""

from transformers import AutoModelForSequenceClassification

from backend.ai.common.device import DEVICE
from backend.ai.common.metadata import ModelMetadata
from backend.ai.common.model_registry import registry
from backend.ai.config import TEXT_MODEL_NAME

REVISION = "d2b342c61775d5dd0221808a79983ed3b86ffd86"


class TextModelLoader:
    model = None
    metadata = None

    def load(self):
        if self.model is None:
            model = AutoModelForSequenceClassification.from_pretrained(
                TEXT_MODEL_NAME, revision=REVISION
            )
            if model.config.id2label != {0: "Human", 1: "ChatGPT"}:
                raise ValueError("Unexpected HC3 labels")
            self.model = model.eval().to(DEVICE)
            self.metadata = ModelMetadata(
                name=TEXT_MODEL_NAME,
                version=REVISION[:8],
                media_type="text",
                architecture=type(model).__name__,
                framework="Transformers",
                task="English reference classifier",
                dataset="HC3",
                input_size="512 tokens per window",
                classes=["Human", "ChatGPT"],
                confidence_threshold=0.5,
                weights_path=TEXT_MODEL_NAME,
                device=str(DEVICE),
                description="Pretrained detector comparing human and ChatGPT answers.",
                author="Hello-SimpleAI",
            )
            registry.register(
                name="text_reference", model=self.model, metadata=self.metadata
            )
        return self.model

    def get_metadata(self):
        self.load()
        return self.metadata


text_loader = TextModelLoader()


def load_text_models():
    """Register the actual loaded encoders, numeric heads and composite scorer."""
    from backend.services.model_registry import register_model

    from .calibration import LABELS, assets
    from .encoders import load_encoder
    from .inference import text_inference

    evaluation, weights = assets()
    load_encoder("roberta")
    register_model("text_reference", text_loader.get_metadata())
    for key, architecture, author, dataset, version in [
        ("e5", "E5 Small", "MayZhou", "RAID", "483fc496"),
        ("desklib", "DeBERTa-v3 large", "Desklib", "Pretrained detector", "5fdea974"),
        (
            "style",
            "Logistic regression · 13 features",
            "Local",
            "DetectRL-X",
            evaluation["version"],
        ),
        (
            "patterns",
            "Logistic regression · character n-grams",
            "Local",
            "DetectRL-X",
            evaluation["version"],
        ),
        (
            "embedding",
            "E5 layer 9 + logistic regression",
            "Local",
            "DetectRL-X",
            evaluation["version"],
        ),
        (
            "detector",
            "Calibrated logistic ensemble",
            "Local",
            "DetectRL-X + MAGE",
            evaluation["version"],
        ),
    ]:
        is_encoder = key in ("e5", "desklib")
        if key == "detector":
            model = text_inference
            title = "English text analysis"
            detail = (
                f"Word-weighted passages. Scores from {evaluation['high']:.2%} lean AI and scores through "
                f"{evaluation['low']:.2%} lean human. Conflicts and limited evidence require review."
            )
        else:
            model = load_encoder(key)[1] if is_encoder else weights[key]
            title, detail = LABELS[key]
        info = ModelMetadata(
            name=title,
            version=version,
            media_type="text",
            architecture=architecture,
            framework="Transformers" if is_encoder else "NumPy / scikit-learn",
            task="English writing analysis",
            dataset=dataset,
            input_size="512 tokens per window" if is_encoder else "Passage",
            classes=["Human", "AI"],
            confidence_threshold=evaluation["high"] if key == "detector" else 0.5,
            weights_path=key if is_encoder else "signals.npz",
            device=str(DEVICE) if is_encoder else "cpu",
            description=detail,
            author=author,
        )
        registry.register("text_" + key, model, info)
        register_model("text_" + key, info)
