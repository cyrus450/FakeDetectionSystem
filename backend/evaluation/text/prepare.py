"""Fetch bounded, pinned public samples and a safetensors-only English checkpoint."""

import concurrent.futures
import hashlib
import json
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

DATA = Path("datasets/text-benchmark")
MODEL = Path("backend/weights/text/e5")
DETECT = (
    "datasets/WUJUNCHAO/DetectRL-X/resolve/cab73b0b0178e52fe148239bb8d1e1e4727a9d6b"
)
MAGE = "datasets/yaful/MAGE/resolve/342663f0a2b775455c023f5d36a1341ff0ec5402"
E5 = "MayZhou/e5-small-lora-ai-generated-detector/resolve/483fc4969592dc20e00e5130e7187b5dd25dbcc7"


def fetch(job):
    url, path, start, size = job
    if path.exists():
        return
    session = requests.Session()
    session.mount(
        "https://",
        HTTPAdapter(
            max_retries=Retry(
                total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504)
            )
        ),
    )
    headers = {} if start is None else {"Range": f"bytes={start}-{start + size - 1}"}
    tmp = path.with_suffix(".part")
    with session.get(
        "https://huggingface.co/" + url, headers=headers, stream=True, timeout=90
    ) as response:
        response.raise_for_status()
        if start is not None and not response.headers.get(
            "Content-Range", ""
        ).startswith(f"bytes {start}-{start + size - 1}/"):
            raise ValueError("Range was not honored")
        with tmp.open("wb") as out:
            for chunk in response.iter_content(1024 * 1024):
                out.write(chunk)
                if out.tell() > size:
                    raise ValueError("Download limit reached")
    if start is not None and tmp.stat().st_size != size:
        raise ValueError("Truncated range")
    tmp.replace(path)
    print(path, path.stat().st_size, flush=True)


def parse_blocks(paths):
    data = b"".join(p.read_bytes() for p in paths).decode("utf8", "ignore")
    decoder = json.JSONDecoder()
    i = 0
    while (i := data.find('{"human_written_text"', i)) != -1:
        try:
            row, i = decoder.raw_decode(data, i)
        except ValueError:
            if len(data) - i > 300_000:
                raise
            break
        if row["lang"] == "english":
            yield row


def encoder_jobs():
    MODEL.mkdir(exist_ok=True, parents=True)
    return [
        (E5 + "/" + n, MODEL / n, None, 140_000_000)
        for n in (
            "model.safetensors",
            "config.json",
            "tokenizer.json",
            "tokenizer_config.json",
            "special_tokens_map.json",
            "vocab.txt",
        )
    ]


def main():
    DATA.mkdir(exist_ok=True, parents=True)
    jobs = encoder_jobs()
    jobs.extend(
        (MAGE + "/" + n, DATA / n, None, 6_000_000)
        for n in ("test_ood_set_gpt.csv", "test_ood_set_gpt_para.csv")
    )
    blocks = [DATA / f"{i}.block" for i in range(190, 270, 8)]
    jobs.extend(
        (DETECT + "/Binary/binary_general_open.json", p, int(p.stem) * 10**6, 8 * 10**6)
        for p in blocks
    )
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        list(pool.map(fetch, jobs))
    rows = list(parse_blocks(blocks))
    (DATA / "english.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(
        len(rows),
        hashlib.sha256((MODEL / "model.safetensors").read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    main()
