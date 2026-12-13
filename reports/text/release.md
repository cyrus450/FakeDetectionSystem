# English text analysis v1.1

The system compares English prose with examples of human and generated writing. A score describes model preference. It cannot verify who wrote something, how much AI was used, whether facts are true or whether passages were copied. Check source material, drafts and editing history before drawing conclusions.

## Measured performance

All figures come from local inference and the saved [evaluation](evaluation.json). Binary accuracy uses a fixed 50% cutoff across every example. Balanced accuracy gives the two classes equal weight. The last four columns use the more conservative review thresholds. Those counts apply to extracted benchmark excerpts before file and language screening.

| Collection | Human / AI | Binary accuracy | Balanced accuracy | Human called AI | AI called human | AI called AI | Sent to review |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DetectRL-X | 1,000 / 1,000 | 95.05% | 95.05% | 3 | 3 | 783 | 399 |
| MAGE GPT-4 | 300 / 300 | 94.83% | 94.83% | 0 | 9 | 154 | 172 |
| TextSight | 633 / 56 | 94.78% | 79.25% | 1 | 12 | 13 | 111 |
| MAGE paraphrased AI | 300 / 300 | 84.17% | 84.17% | 0 | 29 | 58 | 248 |
| MAGE rewritten human | 300 / 300 | 61.83% | 61.83% | 0 | 151 | 2 | 182 |

The [pilot](pilot.json) achieved 97.85% and 68.00% at 50% on DetectRL-X and MAGE respectively. That gap motivated a second round of calibration with separate MAGE development samples. We revisited those two benchmarks, so they are less independent than TextSight. Model weights, thresholds and candidate selection used development examples only. Neither model fitting nor tuning used private app uploads.

The TextSight challenge was reserved for the revised system. The imbalance makes the overall accuracy misleading on its own. Of the 56 AI excerpts, 13 were flagged, 31 went to review, and 12 were labeled human. Only 8 to 12 examples were available per generator. Two generator groups had no automatic AI detections. The false flag rate of 1 in 633 human examples has an approximate 95% Wilson interval of 0.03% to 0.89%. Related sources can widen the real uncertainty. No subgroup, school, language or generator has a guaranteed error rate.

MAGE rewrite tests share the same 300 human controls. The rewritten-human test treats the machine rewrite as positive for editing assistance. This does not imply AI authorship of the original. Avoid summing rows or treating these stress tests as independent samples.

A local PDF export test records a false negative on an AI-written library story. The document's 13.22% AI score fell below the human threshold. The same story was used for interface and export testing, never for fitting.

## Implementation and verification

1. **Document handling.** Paste English prose or upload UTF-8 TXT, DOCX body text and tables, or an extractable PDF. Limits are 5 MiB, 80 PDF pages, 100,000 characters and 12,000 whitespace-separated words. Scanned-only pages, encrypted documents and unsupported inputs receive an error. The PDF reader joins single line wraps. Image text, Word headers, comments and footnotes are excluded. Check reading order on columns and complex layouts.
2. **Baseline.** The [HC3 RoBERTa](https://huggingface.co/Hello-SimpleAI/chatgpt-detector-roberta) baseline scored 55.35% on the 2,000 DetectRL-X test excerpts and 77.50% on MAGE at 50%. All comparisons use the same passages.
3. **Data preparation.** Pinned [DetectRL-X](https://huggingface.co/datasets/WUJUNCHAO/DetectRL-X), [MAGE](https://huggingface.co/datasets/yaful/MAGE) and [TextSight](https://huggingface.co/datasets/textsightai/ai-text-detection-benchmark-2026) samples yielded 10,989 excerpts. The preparation scripts center 80 to 128 words, remove a recurring news instruction, keep DetectRL-X pairs together, and exclude normalized duplicates and repeated spans of 20 tokens across selections. Pretraining overlap, semantic duplicates and data artifacts remain possible. Upstream labels and licensing terms apply. TextSight data is credited to TextSight under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). No source texts are distributed here.
4. **Comparison.** Frozen [E5 Small](https://huggingface.co/MayZhou/e5-small-lora-ai-generated-detector), [Desklib DeBERTa](https://huggingface.co/desklib/ai-text-detector-v1.01) and HC3 run locally. The code verifies the local E5 and DeBERTa weight digests and pins the HC3 revision. Token overflow windows are aggregated in proportion to content tokens.
5. **Writing measurements.** Thirteen style measurements describe length, variation, vocabulary, readability, repetition and punctuation. A human-reference character model measures predictability. Adjacent E5 vector similarities describe continuity. Neither predictability nor similarity is added as a separate vote.
6. **Local training.** Three logistic classifiers fit 3,000 DetectRL-X examples using style, hashed character sequences and E5 layer-nine representations. Encoder weights were frozen. Qwen-Max was excluded from local fitting. The numeric weights are loaded with pickle disabled and compared with the recorded digest.
7. **Selection and review.** Separate partitions used 1,310 examples to fit logistic combinations, 1,250 to choose the lowest validation Brier score across 11 candidates, and 1,540 to set thresholds. The selected ensemble combines all six logits. Per-source thresholds bound the 99th percentile of human scores and the fifth percentile of AI scores with conservative minimum separation. The final human range ends near 22.05% AI score and the AI range starts near 95.23%. Scores in between require review. Documents with fewer than 80 words or little varied prose are inconclusive. Five readable words are required to run.
8. **Explanations.** Each passage contributes in proportion to its word count. Opposing strong passages of at least 80 words trigger review. With known boundaries, 623 of 1,000 paired passages triggered this rule. Three of 500 human-only pairs and one of 500 AI-only pairs also triggered it. The report shows each model's effect with its logit replaced by zero, removal effects for whole passages, and actual rescoring after removing up to ten eligible sentences. Changes describe the model, not author intent.
9. **Persistence.** Authenticated multipart `POST /detect/text` accepts one `file` or `text` field. The service saves the original file and an account-owned result snapshot in `text_reports`. Legacy history entries without snapshots remain summary-only. `GET /detect/text/{id}` reopens the saved calculation. Redaction applies to the downloaded copy only. The original and private snapshot stay in account storage.
10. **Frontend.** `/upload/text` includes the editor, document picker, recent reports and an interactive reader. Quick upload, history, dashboard and the model list use the same service. The interface distinguishes likely human, likely AI, inconclusive and mixed signals. The legacy database values Real and Fake represent the two directions only.
11. **Downloads.** `GET /detect/text/{id}/report.pdf` and `report.json` return private exports. Pass `?redact=true` to remove the source, original name and source digest. Statistics, lengths, dates, report IDs and offsets remain. The PDF uses Unicode codes for unsupported glyphs. The JSON retains normalized text.
12. **Verification.** A separate [full-document check](documents.json) used the first test pair per generator and domain before excerpting. All 10,562 words across 40 documents and 84 passages were recovered in order through authenticated requests. There were 15 human and 16 AI correct calls, seven uncertain results and two mixed signals. This small test reuses benchmark sources. It verifies the path through extraction and aggregation without establishing a new accuracy estimate.

## Local operation

From the repository root, use the project's Python 3.11 environment. Keep the numeric `backend/weights/text/signals.npz` and `reports/text/evaluation.json` together. The three larger encoders remain in local weight directories and the Hugging Face cache. A fresh installation with the project dependencies can fetch and verify the pinned models once.

```sh
.venv/bin/python -m backend.evaluation.text.install
HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false .venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

The existing app requires its configured PostgreSQL database and weights for the other modalities. The text table is created on the first successful analysis or by the normal database initializer. Run the frontend from a second shell.

```sh
cd frontend
npm run build
npm run start -- -H 127.0.0.1 -p 3000
```

## Reproduction

To reproduce the training experiment, run these commands in order from the repository root. They download pinned public research files into the ignored benchmark directory and regenerate the local weights and evaluation files. Use a separate checkout for experiments, since weights and scores can differ across devices and library versions. Restart the API to load a different release.

```sh
.venv/bin/python -m backend.evaluation.text.prepare
.venv/bin/python -m backend.evaluation.text.large_candidate
.venv/bin/python -m backend.evaluation.text.corpus
.venv/bin/python -m backend.evaluation.text.extract
.venv/bin/python -m backend.evaluation.text.supplement
.venv/bin/python -m backend.evaluation.text.train
.venv/bin/python -m backend.evaluation.text.documents
```

Run the focused suite with `.venv/bin/python -m unittest backend.tests.test_text_inference backend.tests.test_text_delivery`. Integration tests use a disposable SQLite directory by default. Set `TEXT_TEST_DATABASE_URL` only to an isolated PostgreSQL test database. The panel and downloads show the exact evaluation stored with each analysis.
