"""Preserve paragraph boundaries and original offsets through document scoring."""

import re
import unicodedata
from functools import cached_property

from .features import sentences


class TextPreprocessor:
    @cached_property
    def tokenizer(self):
        from .encoders import load_encoder

        return load_encoder("roberta")[0]

    @staticmethod
    def clean_text(text):
        text = unicodedata.normalize(
            "NFC", text.replace("\r\n", "\n").replace("\r", "\n")
        )
        return "".join(
            c if c in "\n\t" or unicodedata.category(c)[0] != "C" else " " for c in text
        ).strip()

    def preprocess(self, text):
        result = self.tokenizer(
            self.clean_text(text),
            truncation=True,
            return_overflowing_tokens=True,
            max_length=512,
            padding=True,
            return_tensors="pt",
        )
        result.pop("overflow_to_sample_mapping", None)
        return result


text_preprocessor = TextPreprocessor()


def segment(text):
    """Disjoint, consecutive passages near the training length. Never drop a tail."""
    tokens = list(re.finditer(r"\S+", text))
    if not tokens:
        return []
    boundaries = {a for a, _ in sentences(text)}
    paragraphs = {m.end() for m in re.finditer(r"\n+\s*", text)}
    ranges = []
    i = 0
    while i < len(tokens):
        if len(tokens) - i <= 180:
            end = len(tokens)
        else:
            options = range(i + 80, min(i + 170, len(tokens) - 80) + 1)

            def cost(j, offset=i):
                pos = tokens[j].start()
                penalty = 0 if pos in paragraphs else 18 if pos in boundaries else 70
                return abs(j - offset - 128) + penalty

            end = min(options, key=cost)
        a = tokens[i].start() if i else 0
        b = tokens[end].start() if end < len(tokens) else len(text)
        ranges.append((a, b, end - i))
        i = end
    return ranges
