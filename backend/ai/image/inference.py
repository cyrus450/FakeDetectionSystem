"""Binary inference and optional input-gradient sensitivity from one forward pass."""

import numpy as np
import torch
from PIL import Image

from backend.ai.common.confidence import confidence_label, confidence_percentage
from backend.ai.image.model_loader import image_loader
from backend.ai.image.preprocessing import preprocess_image
from backend.ai.image.specialists import compare
from backend.ai.image.decision.scorer import POLICY


def binary_labels(config):
    aliases = {"fake": "fake", "artificial": "fake", "ai": "fake", "generated": "fake",
               "synthetic": "fake", "hum": "real", "human": "real", "real": "real",
               "authentic": "real", "natural": "real"}
    labels = {int(i): aliases.get(label.strip().lower()) for i, label in config.id2label.items()}
    if set(labels) != {0, 1} or set(labels.values()) != {"fake", "real"}:
        raise ValueError("Image checkpoint must declare an unambiguous binary real/fake mapping")
    return labels


class ImageInference:
    def __init__(self, loaded=None):
        self.model_info = loaded or image_loader.get_model()
        self.model = self.model_info["model"]
        self.processor = self.model_info["processor"]
        self.device = self.model_info["device"]
        self.labels = binary_labels(self.model.config)

    def predict(self, image_path, *, attribution=False, specialists=(), task=None):
        inputs = preprocess_image(image_path, self.processor).to(self.device)
        pixels = inputs["pixel_values"]
        with torch.enable_grad() if attribution else torch.inference_mode():
            if attribution:
                pixels.requires_grad_(True)
            if specialists:
                inputs["output_hidden_states"] = True
            output = self.model(**inputs)
            logits = output.logits[0]
            if logits.shape != (2,) or not torch.isfinite(logits).all().item():
                raise ValueError("Invalid binary classifier output")
            probabilities = logits.detach().softmax(0).cpu().tolist()
            index = int(np.argmax(probabilities))
            research = compare(specialists, output.hidden_states) if specialists else {}
            sensitivity = None
            if attribution:
                target = logits[index]
                if task in research:
                    head = next(h for h in specialists if h.task == task)
                    patches = output.hidden_states[head.layer][0]
                    features = torch.cat([patches.mean(0), patches.std(0, correction=0)])
                    coef = torch.as_tensor(head.coefficients, dtype=features.dtype, device=features.device)
                    a, b, bias = POLICY[task]["weights"]
                    base = logits[0] - logits[1] if self.labels[0] == "fake" else logits[1] - logits[0]
                    # Absolute input gradient of the fitted decision logit.
                    target = a * (features @ coef + head.intercept) + b * base + bias
                gradient, = torch.autograd.grad(target, pixels)
                magnitude = gradient[0].abs().mean(0).detach().cpu().numpy()
                scale = float(np.percentile(magnitude, 99))
                if np.isfinite(magnitude).all() and scale > 0:
                    sensitivity = Image.fromarray(np.uint8(255 * np.clip(magnitude / scale, 0, 1)))
        confidence = probabilities[index]
        result = {"model": self.model_info["name"], "architecture": type(self.model).__name__,
                  "prediction": self.labels[index], "prediction_index": index,
                  "scores": {self.labels[i]: p for i, p in enumerate(probabilities)},
                  "confidence": confidence, "confidence_percent": confidence_percentage(confidence),
                  "confidence_label": confidence_label(confidence), "device": str(self.device)}
        if attribution:
            result["sensitivity_map"] = sensitivity
        if research:
            result["specialist_scores"] = research
        return result


image_inference = ImageInference()
