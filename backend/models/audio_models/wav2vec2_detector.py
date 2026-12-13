import torch.nn as nn

from backend.services.audio_huggingface_loader import (
    load_audio_model
)


class Wav2Vec2Detector(nn.Module):

    def __init__(self):

        super().__init__()

        self.processor, self.network = load_audio_model()

    def forward(
        self,
        input_values
    ):

        output = self.network(
            input_values=input_values
        )

        return output.logits