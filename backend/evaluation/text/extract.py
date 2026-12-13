"""Cache frozen features locally for transparent model comparison."""

import hashlib
import json
import sys
import time

import numpy as np

from backend.ai.text.encoders import DEVICE, encode

from .corpus import DATA, MANIFEST


def main():
    rows = [json.loads(l) for l in MANIFEST.read_text().splitlines()]
    for key in sys.argv[1:] or ("e5", "roberta", "desklib"):
        started = time.perf_counter()
        # Neither pretrained reference needs the specialist training documents.
        pieces = []
        step = 96 if key == "desklib" else 384
        for i in range(0, len(rows), step):
            batch = rows[i : i + step]
            values = np.zeros((len(batch), 385 if key == "e5" else 1))
            ix = [
                j for j, r in enumerate(batch) if key == "e5" or r["split"] != "train"
            ]
            if ix:
                values[ix] = encode(
                    key,
                    [batch[j]["text"] for j in ix],
                    batch_size=8 if key == "desklib" else 12,
                )[0]
            pieces.append(values)
            print(
                key,
                DEVICE,
                i + len(batch),
                round(time.perf_counter() - started, 2),
                flush=True,
            )
        np.savez(
            DATA / f"{key}.npz",
            values=np.concatenate(pieces),
            digest=hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        )


if __name__ == "__main__":
    main()
