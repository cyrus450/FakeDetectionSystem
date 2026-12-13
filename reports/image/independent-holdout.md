# Image detection on 528 additional images

> Historical checkpoint. The [current image report and decision policy](release.md) supersedes the image guidance below.

12 December 2026 · [Full metrics and confusion matrices](independent-holdout.json) · [Earlier pilot](../../backend/evaluation/IMAGE_V2_CHECKPOINT.md)

**The default classifier missed 45 of 48 face swaps and 47 of 48 other manipulated faces in the original files. A Real prediction cannot establish authenticity.** Keep the current model for compatibility only. None of the evaluated candidates supports an automatic decision across these tasks.

## Results

Each cell gives binary accuracy before the app's review rule. Both versions of each image came from the same original. The two face comparisons reuse the same 48 authentic controls.

| Test set | Files per version | Default SigLIP | Ateeqq SigLIP | SMOGY Swin | Logistic fusion |
|---|---:|---:|---:|---:|---:|
| Three generators, original | 384 | 43.75% | 58.07% | 72.14% | 30.99% |
| Three generators, matched JPEG | 384 | 44.27% | 62.50% | 51.82% | 51.04% |
| Face swaps, original | 96 | 53.13% | 58.33% | 53.13% | 58.33% |
| Face swaps, matched JPEG | 96 | 51.04% | 45.83% | 50.00% | 47.92% |
| Other facial manipulations, original | 96 | 51.04% | 57.29% | 70.83% | 44.79% |
| Other facial manipulations, matched JPEG | 96 | 44.79% | 46.88% | 52.08% | 46.88% |

Swin won validation. Its advantage over the default was 28.39 percentage points on original generator data (paired bootstrap 95% interval 21.61 to 34.90) and 7.55 points on matched JPEGs (2.34 to 13.02). The intervals use 4,000 paired resamples within each generator and label. They describe sampling variation within this subset only.

| Generator comparison | Real photos incorrectly flagged out of 192 | Generated images missed out of 192 |
|---|---:|---:|
| Default, original | 86 | 130 |
| Swin, original | 30 | 77 |
| Default, matched JPEG | 81 | 133 |
| Swin, matched JPEG | 173 | 12 |
| Ateeqq, matched JPEG | 26 | 118 |

On original generator images, the default's 60% review rule marked 99 of 384 inconclusive. Of the remaining 285 decisions, 115 were correct (40.35%). On original face swaps it sent one of 48 swaps for review, detected two and labeled the other 45 Real. High model scores were insufficient to screen out errors.

## Method and limits

- All 96 previous pilot images became development data for this new experiment. ADM and BigGAN supplied 48 training originals for one logistic regression on the three classifiers' fake scores. Stable Diffusion 1.5 and GLIDE supplied 48 validation originals. Each original contributed its native and matched versions to the same split. The neural weights stayed fixed.
- Selection used mean validation balanced accuracy over both versions, breaking ties with mean ROC-AUC. Swin scored 65.63%, Ateeqq 57.29%, default 45.83% and fusion 35.42%. All candidates used a fixed 0.5 binary threshold. The held-out comparisons are now historical evidence. Future tuning requires a fresh test set.
- [GenImage Arrow](https://huggingface.co/datasets/nebula/GenImage-arrow) supplied 64 generated images and 64 distinct photographs per generator for VQDM, Midjourney and Wukong. All original photographs were JPEGs and generated images were PNGs. The matched variant center-crops and resamples every image to 256 × 256 with Lanczos, then encodes at JPEG quality 80 with 4:2:0 subsampling. This controls output format and dimensions. It cannot erase past compression, and it changes framing.
- [Arevalo-Ancona and colleagues' facial manipulation dataset](https://zenodo.org/records/22086398), derived from [FFHQ](https://github.com/NVlabs/ffhq-dataset), supplied 48 original portraits, 48 swaps with matching identifiers and 48 other DeepFake images with different identifiers. All were 512 × 512 PNGs. The classifier receives the whole image. The task measures whether it flags the image, without attributing a manipulation type.
- Deterministic samples came from bounded Arrow batches and three spaced ZIP blocks per portrait class. Checks cover file hashes, decoded pixels, ImageNet source names, label provenance and group separation. Near-duplicates, semantic similarity and overlap with outside model training remain possible. The generators were unseen in local development. The sample is too narrow for population accuracy claims.
- The [default](https://huggingface.co/prithivMLmods/deepfake-detector-model-v1), [Ateeqq](https://huggingface.co/Ateeqq/ai-vs-human-image-detector) and [Swin](https://huggingface.co/Smogy/SMOGY-Ai-images-detector) classifiers took 24.6, 23.5 and 25.8 ms per image respectively in batches of eight on Apple MPS. Timing includes model preprocessing and score retrieval, excluding file decoding, variant creation, attribution, face analysis and HTTP.
- Both datasets carry CC BY-NC-SA 4.0 terms. Respect the [additional GenImage terms](https://github.com/GenImage-Dataset/GenImage/blob/main/License). Swin carries CC BY-NC 4.0. Images and local manifests stay under the ignored datasets directory.

## Reproduction

Use the existing Python environment, original pilot manifest and cached checkpoints from the [pilot instructions](../../backend/evaluation/IMAGE_V2_CHECKPOINT.md). The sampler skips complete manifest files on repeat runs. The new corpus occupies about 191 MiB locally.

```sh
.venv/bin/python -m backend.evaluation.sample_image_holdout
HF_HUB_OFFLINE=1 .venv/bin/python -m backend.evaluation.run_image_holdout
.venv/bin/python -m unittest discover -s backend/tests/evaluation
```

The JSON includes hashes, checkpoint revisions, validation metrics, generator breakdowns, review coverage, F1, precision, recall, specificity, false-positive and false-negative rates, ROC-AUC and confusion matrices. Each matrix uses actual classes as rows and predicted classes as columns, ordered Real then Fake. The portrait keys swap and fake refer to the two source archives.
