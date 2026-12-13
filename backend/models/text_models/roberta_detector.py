import torch.nn as nn

from backend.services.huggingface_loader import (
    load_huggingface_model
)


class TextDetector(nn.Module):

    def __init__(self):

        super().__init__()

        self.tokenizer, self.network = load_huggingface_model()

    def forward(
        self,
        input_ids,
        attention_mask
    ):

        output = self.network(
            input_ids=input_ids,
            attention_mask=attention_mask
        )

        return output.logits