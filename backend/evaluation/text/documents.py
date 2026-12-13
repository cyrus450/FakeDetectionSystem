"""Small full-length integration probe using test pairs, never a new holdout."""

import json
import re
from collections import Counter
from pathlib import Path

from backend.ai.text.inference import UnsupportedText, text_inference
from backend.ai.text.preprocessing import text_preprocessor

from .corpus import DATA, MANIFEST, digest


def inputs():
    selected = {}
    for line in MANIFEST.read_text().splitlines():
        row = json.loads(line)
        if row["split"] == "test":
            selected.setdefault((row["domain"], row["model"]), row["group"])
    for line in (DATA / "english.jsonl").read_text().splitlines():
        pair = json.loads(line)
        key = pair["domain"], pair["model"]
        if selected.get(key) != digest(pair["human_written_text"]):
            continue
        del selected[key]
        for label, column in (
            ("human", "human_written_text"),
            ("ai", "llm_generated_text"),
        ):
            source = re.sub(
                r"^Given a document to generate the summary of the document\.\s*Article:\s*",
                "",
                pair[column].strip(),
            )
            yield {"domain": key[0], "generator": key[1], "label": label}, source
    if selected:
        raise ValueError("Missing full documents")


def main(analyze=text_inference.analyze):
    rows = []
    for entry, source in inputs():
        try:
            report = analyze(source)
            actual = "".join(p["text"] for p in report["passages"])
            if actual != text_preprocessor.clean_text(source):
                raise ValueError("Coverage mismatch")
            m = report["metadata"]
            entry.update(
                words=m["words"],
                passages=m["passages"],
                state=report["decision"]["state"],
                ai_score=report["decision"]["ai_score"],
            )
        except UnsupportedText:
            entry.update(state="unsupported")
        rows.append(entry)
        print(len(rows), entry["label"], entry["state"], flush=True)
    counts = {
        label: dict(Counter(r["state"] for r in rows if r["label"] == label))
        for label in ("human", "ai")
    }
    Path("reports/text/documents.json").write_text(
        json.dumps({"counts": counts, "details": rows}, indent=2, allow_nan=False)
        + "\n"
    )
    print(counts)


if __name__ == "__main__":
    main()
