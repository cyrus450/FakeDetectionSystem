"""Deterministic, paired, source-isolated English excerpts. No application uploads."""

import csv
import json
import re
from collections import Counter, defaultdict
from hashlib import sha256

from .prepare import DATA

MANIFEST = DATA / "manifest.jsonl"
FAMILIES = ("deepseek-v3", "gemini-2.5-flash", "gpt-4o", "qwen-max")
DOMAINS = ("News", "Novel", "SEO", "Webtext", "Wiki")


def digest(text):
    return sha256(text.encode()).hexdigest()


def excerpt(text):
    # Remove input instructions and bypass headings and trailing dataset boilerplate.
    text = re.sub(
        r"^Given a document to generate the summary of the document\.\s*Article:\s*",
        "",
        text.strip(),
    )
    words = text.split()
    n = min(len(words), 128)
    start = (len(words) - n) // 2
    return " ".join(words[start : start + n])


def keys(text):
    tokens = re.findall(r"[a-z0-9]+", text.casefold())
    return {digest(" ".join(tokens))} | {
        digest(" ".join(tokens[i : i + 20])) for i in range(len(tokens) - 19)
    }


def valid(text):
    return (
        len(text.split()) >= 80
        and len(text) < 1700
        and sum(c.isalpha() for c in text) > 260
    )


def build():
    pool = defaultdict(list)
    for line in (DATA / "english.jsonl").read_text().splitlines():
        row = json.loads(line)
        if (
            row["lang"] != "english"
            or row["model"] not in FAMILIES
            or row["domain"] not in DOMAINS
        ):
            raise ValueError("Unexpected source")
        pool[row["split"], row["model"], row["domain"]].append(row)
    used = set()
    result = []
    for (part, model, domain), pairs in sorted(pool.items()):
        if part == "train" and model == "qwen-max":
            continue
        plan = (
            [("train", 100), ("stack", 25), ("validation", 30), ("threshold", 35)]
            if part == "train"
            else [("test", 50)]
        )
        pairs.sort(key=lambda r: digest("v1/" + r["human_written_text"]))
        for split, count in plan:
            for _ in range(count):
                while True:
                    row = pairs.pop()
                    texts = [
                        excerpt(row[k])
                        for k in ("human_written_text", "llm_generated_text")
                    ]
                    if not all(map(valid, texts)) or texts[0] == texts[1]:
                        continue
                    sig = keys(texts[0]) | keys(texts[1])
                    if not sig & used:
                        used.update(sig)
                        break
                group = digest(row["human_written_text"])
                for label, text in enumerate(texts):
                    result.append(
                        {
                            "text": text,
                            "label": label,
                            "group": group,
                            "split": split,
                            "domain": domain,
                            "model": model,
                            "source": "DetectRL-X",
                        }
                    )
    # Evaluate rewrites separately. They share human controls with the external check.
    for name, suffix, end in (
        ("external", "", "gpt4"),
        ("rewrite", "_para", "gpt4_para"),
        ("polish", "_para", "human_para"),
    ):
        with (DATA / f"test_ood_set_gpt{suffix}.csv").open(
            encoding="utf-8-sig"
        ) as file:
            rows = list(csv.DictReader(file))
        for domain in ("cnn", "imdb", "pubmed", "dialogsum"):
            for label, key in [(1, end), (0, "human")]:
                if not label and name != "external":
                    continue
                chosen = 0
                for row in sorted(rows, key=lambda r: digest(r["text"])):
                    if row["src"] != domain + "_" + key:
                        continue
                    if int(row["label"]) != 1 - label:
                        raise ValueError("MAGE label mismatch")
                    text = excerpt(row["text"])
                    if not valid(text):
                        continue
                    sig = keys(text)
                    if sig & used:
                        continue
                    used.update(sig)
                    result.append(
                        {
                            "text": text,
                            "label": label,
                            "group": digest(row["text"]),
                            "split": name,
                            "domain": domain,
                            "model": key,
                            "source": "MAGE",
                        }
                    )
                    chosen += 1
                    if chosen >= 75:
                        break
    return result


if __name__ == "__main__":
    rows = build()
    print(Counter((r["split"], r["label"]) for r in rows))
    MANIFEST.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    )
