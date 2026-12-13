"""Frozen English baselines. Keep every token, including overflow windows."""

import hashlib
from functools import lru_cache

import numpy as np
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from backend.ai.common.device import DEVICE
from backend.ai.config import TEXT_MODEL_NAME, TEXT_WEIGHTS_DIR

E5 = TEXT_WEIGHTS_DIR / "e5"
E5_SHA = "3f2f1924eea9860632c021786e2155549ba153b2506e0d4f64c67097467256bd"


@lru_cache
def load_encoder(key):
    if key == "e5":
        with (E5 / "model.safetensors").open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != E5_SHA:
                raise ValueError("Unverified E5 checkpoint")
        model = (
            AutoModelForSequenceClassification.from_pretrained(
                E5, local_files_only=True
            )
            .eval()
            .to(DEVICE)
        )
        if model.config.id2label != {0: "LABEL_0", 1: "LABEL_1"}:
            raise ValueError("Unexpected E5 labels")
        tokenizer = AutoTokenizer.from_pretrained(E5, local_files_only=True)
    elif key == "desklib":
        from safetensors.torch import load_file
        from transformers import AutoConfig, AutoModel

        path = TEXT_WEIGHTS_DIR / "desklib"
        with (path / "model.safetensors").open("rb") as stream:
            if (
                hashlib.file_digest(stream, "sha256").hexdigest()
                != "c024a1704c65f5a4bffeda58745c58fc0ed67d6ca07b158b068a257238815265"
            ):
                raise ValueError("Unverified DeBERTa checkpoint")
        config = AutoConfig.from_pretrained(path, local_files_only=True)
        with torch.device("cpu"):
            model = AutoModel.from_config(config)
        weights = load_file(path / "model.safetensors")
        head = torch.nn.Linear(config.hidden_size, 1)
        head.load_state_dict(
            {k: weights.pop("classifier." + k) for k in ("bias", "weight")}
        )
        model.load_state_dict(
            {k.removeprefix("model."): v for k, v in weights.items()},
            strict=True,
            assign=True,
        )
        model = (model.eval().to(DEVICE), head.eval().to(DEVICE))
        tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
    elif key == "roberta":
        from .model_loader import text_loader

        model = text_loader.load()
        if model.config.id2label != {0: "Human", 1: "ChatGPT"}:
            raise ValueError("Unexpected HC3 labels")
        tokenizer = AutoTokenizer.from_pretrained(
            TEXT_MODEL_NAME, revision="d2b342c61775d5dd0221808a79983ed3b86ffd86"
        )
    else:
        raise ValueError("Unknown text encoder")
    return tokenizer, model


@torch.inference_mode()
def encode(key, texts, batch_size=12):
    tokenizer, model = load_encoder(key)
    # The fast tokenizer emits a mapping for every overflow sequence.
    tok = tokenizer(
        texts,
        truncation=True,
        max_length=512,
        padding=False,
        return_overflowing_tokens=True,
        return_attention_mask=False,
        return_token_type_ids=False,
    )
    ids, owners = tok["input_ids"], tok["overflow_to_sample_mapping"]
    sizes = np.array([max(1, len(row) - 2) for row in ids])
    result = np.zeros((len(texts), 385 if key == "e5" else 1), dtype=np.float64)
    order = sorted(range(len(ids)), key=lambda i: len(ids[i]))
    for start in range(0, len(order), batch_size):
        ix = order[start : start + batch_size]
        n = ((max(len(ids[i]) for i in ix) + 31) // 32) * 32
        matrix = torch.tensor(
            [ids[i] + [tokenizer.pad_token_id] * (n - len(ids[i])) for i in ix],
            device=DEVICE,
        )
        mask = torch.tensor(
            [[1] * len(ids[i]) + [0] * (n - len(ids[i])) for i in ix], device=DEVICE
        )
        if key == "desklib":
            encoder, head = model
            state = encoder(input_ids=matrix, attention_mask=mask).last_hidden_state
            values = head(
                (state * mask.unsqueeze(-1)).sum(1) / mask.sum(1, keepdim=True)
            )
        else:
            out = model(
                input_ids=matrix, attention_mask=mask, output_hidden_states=key == "e5"
            )
            values = (out.logits[:, 1] - out.logits[:, 0]).unsqueeze(1)
        if key == "e5":
            state = out.hidden_states[9]
            pooled = (state * mask.unsqueeze(-1)).sum(1) / mask.sum(1, keepdim=True)
            values = torch.cat([values, pooled], 1)
        for i, v in zip(ix, values.float().cpu().numpy(), strict=True):
            result[owners[i]] += sizes[i] * v
    counts = np.bincount(owners, weights=sizes, minlength=len(texts))
    if (counts <= 0).any() or not np.isfinite(result).all():
        raise ValueError("Incomplete or invalid inference")
    return result / counts[:, None], counts.astype(int)
