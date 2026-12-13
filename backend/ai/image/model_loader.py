"""Register the actual primary detector and its runtime metadata."""

from backend.ai.common.metadata import ModelMetadata
from backend.ai.common.model_registry import registry
from backend.ai.image.decision.scorer import POLICY, REVIEW_BELOW
from backend.ai.image.specialists import configured_heads, ARTIFACT_DIR
from backend.ai.image.loaders.image_detector_loader import load_image_detector


class ImageModelLoader:
    def __init__(self):
        self.models = {}
        self.metadata = {}

    def load(self):
        if not self.models:
            primary = load_image_detector()
            model = primary["model"]
            name = primary["name"]
            metadata = ModelMetadata(
                name=name, version="pretrained", media_type="image",
                architecture=type(model).__name__, framework="Transformers",
                task="Binary image classification", dataset="See checkpoint model card",
                input_size=str(primary["processor"].size), classes=list(model.config.id2label.values()),
                confidence_threshold=REVIEW_BELOW, weights_path=primary["checkpoint"],
                device=str(primary["device"]), description="Pretrained image classifier",
                author=name.partition("/")[0],
            )
            registry.register(name="primary_image_detector", model=model, metadata=metadata)
            self.specialists = configured_heads(primary["checkpoint"])
            for head in self.specialists:
                key = f"image_{head.task}"
                info = ModelMetadata(
                    name=f"SigLIP / {head.task.title()}", version=POLICY["version"], media_type="image",
                    architecture=f"Linear classifier on SigLIP layer {head.layer}", framework="NumPy",
                    task="AI generation" if head.task == "generation" else "Portrait manipulation",
                    dataset="GenImage" if head.task == "generation" else "SegDeep",
                    input_size="1536 pooled features", classes=["real", "fake"], confidence_threshold=REVIEW_BELOW,
                    weights_path=str(ARTIFACT_DIR / f"{head.task}.json"), device="CPU",
                    description="Locally trained specialist using shared image features.", author="Local training")
                self.metadata[key] = info
                registry.register(name=key, model=head, metadata=info)
            self.metadata["primary"] = metadata
            self.models["primary"] = primary
        return self.models

    get_models = load

    def get_model(self):
        return self.load()["primary"]

    def get_metadata(self):
        self.load()
        return self.metadata["primary"]

    def get_registry_model(self):
        return registry.get("primary_image_detector")

    def get_registry_metadata(self):
        return registry.get_metadata("primary_image_detector")


image_loader = ImageModelLoader()
