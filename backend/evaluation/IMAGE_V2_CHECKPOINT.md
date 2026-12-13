# Image detection checkpoint · 12 December 2026

> Historical checkpoint. The [current image report and decision policy](../../reports/image/release.md) supersedes the image guidance below.

The [subsequent evaluation on 528 additional images](../../reports/image/independent-holdout.md) supersedes the pilot for assessing reliability. The default missed 45 of 48 original face swaps. No evaluated model is reliable enough to establish authenticity.

The [specialist comparison](../../reports/image/specialists.md) adds optional research scores for AI generation and portrait manipulation. The primary prediction remains unchanged.

## Runtime

The authenticated image route uses `image_detection_service`, `ImagePipeline`, `ImageInference` and `ImageScorer`. The default [prithivMLmods checkpoint](https://huggingface.co/prithivMLmods/deepfake-detector-model-v1) loads from `backend/weights/image/deepfake_detector_v1`. Its local weights have SHA-256 `3b01cae13bf09b60a11d64b4eb5f11892b5a0d561c4fa3162cf730149ab8fa89`. Runtime inspection identified SiglipForImageClassification, a 224 × 224 processor, class 0 Fake and class 1 Real. The local processor controls resizing and normalization. The default used Apple MPS on the Mac and CPU under sandbox restrictions.

The earlier decision combined five weights totaling 0.90 and penalized absent faces. The current route uses the winning softmax class and sends scores below 0.60 to manual review. The threshold is an operational choice without calibration. Confidence consistently describes the leading class on a 0–1 scale, even for Inconclusive. Percentage fields are explicit. The legacy authenticity_score is the Real class score times 100. The report, database and history share the same final prediction and score.

The optional local [InsightFace buffalo_l weights](https://github.com/deepinsight/insightface/tree/master/python-package#license) are restricted to noncommercial research. Face detection and landmarks run on CPU. Face counts, geometry and image quality do not decide authenticity. Missing detection and zero faces remain distinct. Forensic measurements use a grid-aligned native crop up to 1024 × 1024. JPEG grid measurements require native JPEG pixels. ELA, residual noise, FFT/DCT energy, LBP entropy, edges, Laplacian sharpness, tile brightness, dark pixels and EXIF presence are descriptive. The input gradient shows sensitivity of the winning logit. No validated shadow, forgery localization or face-swap verdict is available.

The duplicate SigLIP loader now imports the active loader. Historical weights, standalone training scripts, the separate active_model directory, older visual/report rules, generic detection engine and experimental fusion/calibration utilities are outside the image API path. No neural checkpoint was trained or modified. Upload and result rows commit together after report validation. Failure rolls back both and removes the new file. The full report and embedded previews are response-only. History retains the summary.

## Research pilot

[GenImage Arrow](https://huggingface.co/datasets/nebula/GenImage-arrow) uses 0 for photographs and 1 for generated images. Respect the [upstream noncommercial terms](https://github.com/GenImage-Dataset/GenImage/blob/main/License) and CC BY-NC-SA 4.0. No source images are distributed with this report. The sampler reads bounded edge batches at a pinned revision, checks source names and decoded pixels, and records provenance. This convenience sample has 12 originals per class per family. The release's validation alias duplicates its test partition. We used distinct generator families within the release's test data for a local pilot only.

| Local split | Families | Originals | Use |
|---|---|---:|---|
| Train | ADM, BigGAN | 48 | Fit two logistic regression comparisons |
| Validation | Stable Diffusion 1.5 | 24 | Select by balanced accuracy, then ROC-AUC |
| Test | GLIDE | 24 | Compare frozen winner with default |

Both native and JPEG quality 80 variants stay with their originals. GLIDE is held out locally. Overlap with third-party pretraining is unknown. Every original real sample was JPEG and every generated sample PNG. Recompression cannot remove all [compression and resolution bias](https://arxiv.org/abs/2403.17608).

| Candidate | Validation balanced accuracy | Median MPS classifier time |
|---|---:|---:|
| Default SigLIP | 33.3% | 37.9 ms |
| [Ateeqq SigLIP](https://huggingface.co/Ateeqq/ai-vs-human-image-detector) | 52.1% | 38.8 ms |
| [SMOGY Swin](https://huggingface.co/Smogy/SMOGY-Ai-images-detector) | 87.5% | 39.3 ms |
| Forensics only | 79.2% | — |
| Forensics plus default fake score | 66.7% | — |

Classifier timing covers preprocessing through score extraction, excluding attribution, face processing, other forensics and HTTP. The regression features are peak ELA difference, mean noise, edge fraction, Laplacian variance and LBP entropy. Selection was unchanged on CPU and MPS.

| Held-out comparison | Default correct | Swin correct |
|---|---:|---:|
| Native | 14/24 | 17/24 |
| JPEG quality 80 | 15/24 | 13/24 |
| Offline Chrome screenshots | 14/24 | 14/24 |
| Copy-move vs control | 13/24 | 12/24 |

These are forced binary comparisons at 0.5. With the default review rule, 4 native cases were inconclusive and 12 of 20 decisions were correct. The default missed 9 of 12 generated originals before review. Swin missed 6. Screenshots render the same content in a 640 × 480 viewport. The separate editing probe pairs each of 12 real photos with a PNG control and a PNG containing a copy of its upper-left ninth in the center. Only the edit is labeled fake. These probes reuse the held-out originals and cannot be pooled as independent samples.

Keep the default pending stronger evidence. Swin is CC BY-NC 4.0 and its native advantage did not persist across transformations. Further candidates reviewed include [ViT](https://huggingface.co/DataScienceProject/Vit), [ConvNeXt](https://huggingface.co/Imagers/imager-1-pro), and [ResNet, EfficientNet and Xception face benchmarks](https://github.com/SCLBD/DeepfakeBench#-results). They were not measured locally. Generic classification weights and face-only benchmarks cannot establish image provenance performance. A larger format-matched benchmark with independent source identities and licensed real edits and face swaps is needed before deployment or fine-tuning.

## Reproduction from the repository root

Use the existing Python 3.11 virtual environment. The full app expects the existing PostgreSQL service and project checkpoints. Run the following in separate terminals.

```sh
.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
cd frontend && npm run dev
```

Run focused checks with a temporary SQLite database by default. For PostgreSQL, set IMAGE_TEST_DATABASE_URL only to a disposable test instance. Never use the application database for tests.

```sh
.venv/bin/python -m unittest discover -s backend/tests/evaluation
HF_HUB_OFFLINE=1 .venv/bin/python -m unittest backend.tests.test_preprocessing backend.tests.test_image_inference backend.tests.test_image_delivery
(cd frontend && npm run lint && npm run build)
```

The cached pilot already contains the manifest. Only if missing, use `.venv/bin/python -m backend.evaluation.sample_genimage --per-class 12` after reviewing the terms. Both alternative model revisions in run_image_pilot.py must already be cached. To include the optional screenshot and edit probes, install playwright-core in a temporary directory and use installed Chrome.

```sh
tools_dir=$(mktemp -d)
npm install --prefix "$tools_dir" --ignore-scripts playwright-core@1.66.0
NODE_PATH="$tools_dir/node_modules" HF_HUB_OFFLINE=1 .venv/bin/python -m backend.evaluation.run_image_pilot --stress --output reports/image/genimage-mps.json
```

See the [MPS report](../../reports/image/genimage-mps.json) and [original CPU pilot](../../reports/image/genimage-pilot.json) for metrics, confusion matrices and review coverage. Reruns on these same samples are reproducibility checks.
