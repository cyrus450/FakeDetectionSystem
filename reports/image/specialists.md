# Separate image classifiers · 12 December 2026

Two experimental logistic classifiers share the frozen SigLIP encoder with the original classifier. One scores AI generation. The other scores whole-portrait manipulation and cannot identify a particular editing technique. Use these scores for noncommercial research. This document describes the original head selection. The [current image policy](release.md) uses these classifiers for saved image decisions. Video frames are outside this policy.

## Results on 384 fresh originals

The table compares predictions at a fixed binary threshold of 0.5 before the app's manual review rule or single-face requirement. The two portrait comparisons share 64 genuine controls. Each JPEG is a transformed copy of an original, not another independent sample.

| Task | Original files | Default accuracy | Specialist accuracy | Default matched JPEG | Specialist matched JPEG |
|---|---:|---:|---:|---:|---:|
| Stable Diffusion 1.4 vs photographs | 192 | 32.29% | 65.10% | 34.38% | 65.10% |
| Face swaps vs authentic portraits | 128 | 49.22% | 85.94% | 50.78% | 80.47% |
| Other manipulated faces vs authentic portraits | 128 | 50.78% | 75.00% | 50.00% | 71.88% |

The portrait classifier flagged 61 of 64 swaps and 47 of 64 other manipulations. False alarms rose from 2 to 15 of 64 genuine portraits. On JPEGs the specialist flagged 20 genuine portraits. The generation classifier missed 50 of 96 generated originals and flagged 17 of 96 photographs. These limitations rule out automatic attribution.

The initial comparison used portraits with exactly one detected face. The initial 640-pixel detector met this condition for 69 of 192 original portraits. After observing low coverage, we compared single-scale and multi-scale detection on the 96 validation images. Coverage rose from 39 to 92. The revised 128 and 640 pixel detector returned exactly one face for 183 of 192 original portraits and 183 of 192 JPEGs. The other nine per version returned multiple faces. This coverage recheck used the same test images and measures eligibility, not face localization accuracy. Among displayed original comparisons, the classifier flagged 59 of 61 swaps, 47 of 61 other manipulations and 14 of 61 genuine portraits.

[Generation results](specialist-generation.json) · [Portrait results](specialist-portrait.json) · [Original coverage](portrait-coverage-640.json) · [Revised coverage](portrait-coverage.json)

## Method

- Training used earlier development images, including records previously evaluated in the [earlier holdout](independent-holdout.md). All 384 test originals in this experiment were new. File hashes, decoded pixel hashes, ImageNet source names and SegDeep source IDs were checked. Matching real and swap IDs stayed together. Distinct IDs cannot guarantee distinct people or exclude prior exposure during third-party training.
- Generation training used 304 originals from ADM, BigGAN, Midjourney and VQDM. Validation used 152 from GLIDE and Wukong. Stable Diffusion 1.5 was excluded. The test covered only one new generator version, with 96 images per class.
- Portrait training used 240 images, validation used 96 and testing used 192. Each partition included equal counts of genuine, swapped and other manipulated portraits. Training balanced genuine and manipulated labels. The samples come from one collection of aligned portraits. Generalization to candid scenes or unrelated edits remains untested.
- Both tasks used native images and 256 × 256 center-cropped, resampled JPEGs at quality 80. The native GenImage classes differ by file format and source resolution. Common output encoding cannot remove all compression history.
- We fit 12 candidates per task using patch means and standard deviations at SigLIP layers 3, 6, 9 and 12 and logistic regression C values of 0.001, 0.01 and 0.1. Validation selection maximized the lowest balanced accuracy over the task's conditions, then mean balanced accuracy and mean ROC-AUC. Generation selected layer 12 and C 0.001. Portraits selected layer 3 and C 0.1. No neural parameters changed.
- Sources include [GenImage Arrow](https://huggingface.co/datasets/nebula/GenImage-arrow) with [additional upstream terms](https://github.com/GenImage-Dataset/GenImage/blob/main/License) and [Arevalo-Ancona et al.'s FFHQ-derived facial manipulation dataset](https://zenodo.org/records/22086398). Both releases list CC BY-NC-SA 4.0. The optional [InsightFace pretrained models](https://github.com/deepinsight/insightface/tree/master/python-package#license) are for noncommercial research.

## Use locally

See the [current report guide](release.md) for startup, scoring, storage and evaluation.

The trained JSON coefficients are included in [the specialists directory](../../backend/weights/image/specialists). The 202 MiB training sample under `datasets/image-specialists` stays local. For reproduction, first prepare the [pilot](../../backend/evaluation/IMAGE_V2_CHECKPOINT.md) and [earlier holdout](independent-holdout.md). Run the following from the repository root. The training commands replace the corresponding local coefficients and reports.

```sh
.venv/bin/python -m backend.evaluation.sample_specialists
HF_HUB_OFFLINE=1 .venv/bin/python -m backend.evaluation.train_specialists generation
HF_HUB_OFFLINE=1 .venv/bin/python -m backend.evaluation.train_specialists portrait
HF_HUB_OFFLINE=1 .venv/bin/python -m backend.evaluation.check_portrait_coverage
.venv/bin/python -m unittest discover -s backend/tests/evaluation
HF_HUB_OFFLINE=1 .venv/bin/python -m unittest backend.tests.test_preprocessing backend.tests.test_image_inference backend.tests.test_image_delivery
```
