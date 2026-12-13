"""Add domain-diverse development passages and an untouched external challenge."""

import csv
import json
import time
from collections import Counter, defaultdict

import numpy as np

from backend.ai.text.encoders import DEVICE, encode

from .corpus import MANIFEST, digest, excerpt, keys, valid
from .prepare import DATA, MAGE, fetch

EXTRA = DATA / "supplement.jsonl"
CHALLENGE = "datasets/textsightai/ai-text-detection-benchmark-2026/resolve/423b1768f0827675295fd6dc3cd255ad2f411183/data/"
FILES = [
    "ai_generated_2026-09-29",
    "human_literature_publicdomain",
    "human_pmc_ccby_nonanglophone",
    "human_wikipedia_pre2022",
]


def build():
    dev = DATA / "mage-valid.csv"
    fetch((MAGE + "/valid.csv", dev, None, 73000000))
    existing = [json.loads(line) for line in MANIFEST.read_text().splitlines()]
    used = set()
    for r in existing:
        used.update(keys(r["text"]))
    with dev.open(encoding="utf-8-sig") as stream:
        pools = defaultdict(list)
        for r in csv.DictReader(stream):
            src = r["src"]
            if src.endswith("_human") or "trubo" in src or "davinci" in src:
                ai = int(not src.endswith("_human"))
                if int(r["label"]) != 1 - ai:
                    raise ValueError("Unexpected MAGE label")
                pools[src.split("_")[0], ai].append(r)
    for domain in ("cmv", "eli5", "sci", "squad", "tldr", "wp", "xsum"):
        for label in (0, 1):
            pool = sorted(pools[domain, label], key=lambda r: digest(r["text"]))
            for split, n in (("stack", 40), ("validation", 25), ("threshold", 35)):
                while n:
                    r = pool.pop()
                    text = excerpt(r["text"])
                    if not valid(text):
                        continue
                    sig = keys(text)
                    if sig & used:
                        continue
                    used.update(sig)
                    yield {
                        "split": split,
                        "domain": domain,
                        "model": r["src"],
                        "source": "MAGE-valid",
                        "text": text,
                        "group": digest(r["text"]),
                        "label": label,
                    }
                    n -= 1
    for name in FILES:
        path = DATA / (name + ".jsonl")
        fetch((CHALLENGE + path.name, path, None, 800000))
        for line in path.read_text().splitlines():
            r = json.loads(line)
            if r["label"] not in {"ai", "human"}:
                raise ValueError("Unexpected challenge label")
            text = excerpt(r["text"])
            if not valid(text) or (sig := keys(text)) & used:
                continue
            used.update(sig)
            yield {
                "split": "challenge",
                "domain": r["source"],
                "model": r["source"],
                "source": "TextSight",
                "text": text,
                "group": digest(r["text"]),
                "label": int(r["label"] == "ai"),
            }


def main():
    rows = list(build())
    print(Counter((r["split"], r["label"]) for r in rows), flush=True)
    EXTRA.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    )
    checksum = digest(EXTRA.read_text())
    for key in ("e5", "roberta", "desklib"):
        path = DATA / ("supplement-" + key + ".npz")
        if path.exists() and np.load(path)["digest"].item() == checksum:
            continue
        pieces = []
        start = time.perf_counter()
        for i in range(0, len(rows), 96):
            texts = [r["text"] for r in rows[i : i + 96]]
            pieces.append(
                encode(key, texts, batch_size=8 if key == "desklib" else 12)[0]
            )
            print(
                key,
                DEVICE,
                i + len(texts),
                round(time.perf_counter() - start, 1),
                flush=True,
            )
        np.savez(path, values=np.concatenate(pieces), digest=checksum)


if __name__ == "__main__":
    main()
