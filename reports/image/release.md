# Image report and decision policy v1.0

The image workspace at [/upload/image](http://127.0.0.1:3000/upload/image) supports one still JPEG, PNG or WebP up to 10 MiB and 25 megapixels. The model estimates whether an image resembles samples in its training data. A high score can be wrong. Check provenance before acting on the result.

## Decision path

- The checkpoint loader verifies the label mapping. The local prithivMLmods/deepfake-detector-model-v1 checkpoint uses SiglipForImageClassification with class 0 fake and class 1 real. The processor receives an oriented RGB frame at 224 × 224. Transparency is composited on white.
- InsightFace buffalo_l searches at two detector scales on an oriented frame bounded to 1024 pixels. Exactly one face with a clipped height at least 20% of the shorter frame side selects the portrait classifier. Otherwise the generation classifier runs. A missing face carries no penalty. The 20% cutoff is an operational choice. Small faces, group shots, missed detections and generated portraits can end up with the wrong check.
- The two logistic classifiers share a single frozen SigLIP forward pass and use 1,536 pooled feature values each. The generation classifier uses layer 12 and the portrait classifier uses layer 3. The [earlier comparison](specialists.md) describes training, previous experiments, data sources and license restrictions. No neural weights were fine-tuned.
- We reused the earlier validation and test files as development data for score adjustment. The generation task used 344 originals and the portrait task used 288, each with a matching JPEG variant. Five-fold grouped validation kept related controls and transformations together. We compared raw specialist scores, logistic adjustment on the specialist logit and a learned combination with the reference logit. Class-balanced Brier scores were 0.1892, 0.1813 and 0.1824 for generation and 0.1802, 0.1665 and 0.1670 for portraits. Lower is better. The adjusted specialist won both comparisons. See [fitted coefficients and file fingerprints](../../backend/ai/image/decision/policy.json).
- The decision uses the selected adjusted score for fake and its complement for real. The reported confidence is the higher score. It is not a verified probability of correctness. A value below 60%, a uniform frame, a side shorter than 64 pixels or a missing required specialist yields Inconclusive. The original classifier remains visible for context. Disabling specialists with IMAGE_SPECIALISTS=0 forces manual review.
- The optional gradient image shows input sensitivity. Native crop recompression, residuals, JPEG boundaries, FFT, DCT, texture, edges, brightness and face landmarks are descriptive. None receives an arbitrary vote. The system cannot establish shadow consistency, identify a generator or prove the location of a local forgery.

## Held-out evaluation

The evaluation runs the automatic route, including the face detector, on 432 additional images. GenImage contributes 144 real images and 144 generated images. SegDeep contributes 48 genuine portraits, 48 swaps and 48 other edits. Both portrait comparisons use the same 48 genuine controls. The three generator families subdivide the generation result. The checks exclude repeated hashes, decoded pixels, source photograph names and portrait group IDs from earlier sets. They cannot exclude all identity overlap or unknown pretraining overlap.

These are small, bounded samples of existing collections. Some generators also appeared during training. All generated GenImage files in this check were PNGs and all photographs were JPEGs. Matching geometry and recompression may leave traces of that difference. Stable Diffusion 1.5 was particularly difficult. No universal accuracy claim follows from these results.

See the [full metrics](release.json) and [stress tests](release-probes.json) for precision, recall, specificity, balanced accuracy, F1, AUC and confusion matrices. Rows of each matrix are true real and true fake. Columns are predicted real and predicted fake. Native and JPEG runs reuse originals. The JPEG condition center-crops to 256 × 256, resaves at quality 80, then uses a lossless PNG wrapper to avoid another lossy encoding. Screenshot and local copy-move probes reuse a fixed subset and are not independent test samples.

## Observed results on 12 December 2026

Base and selected accuracy force a binary prediction at 0.50 on every file. Review counts apply the operational rule separately. Correct, false flags and misses cover automatic decisions only. False flags are real files called fake. Misses are fake files called real.

| View | Cohort | Files | Base | Selected | Review | Correct | False flags | Misses |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Original | Generation | 288 | 42.71% | 68.40% | 71 | 157 | 25 | 35 |
| Original | ADM | 96 | 41.67% | 75.00% | 25 | 54 | 9 | 8 |
| Original | VQDM | 96 | 33.33% | 81.25% | 17 | 68 | 10 | 1 |
| Original | SD 1.5 | 96 | 53.12% | 48.96% | 29 | 35 | 6 | 26 |
| Original | Face swaps | 96 | 52.08% | 91.67% | 14 | 80 | 0 | 2 |
| Original | Other face edits | 96 | 54.17% | 75.00% | 22 | 59 | 0 | 15 |
| JPEG 80 | Generation | 288 | 44.44% | 68.06% | 65 | 159 | 30 | 34 |
| JPEG 80 | ADM | 96 | 42.71% | 72.92% | 27 | 53 | 9 | 7 |
| JPEG 80 | VQDM | 96 | 30.21% | 81.25% | 11 | 70 | 14 | 1 |
| JPEG 80 | SD 1.5 | 96 | 60.42% | 50.00% | 27 | 36 | 7 | 26 |
| JPEG 80 | Face swaps | 96 | 57.29% | 89.58% | 17 | 74 | 2 | 3 |
| JPEG 80 | Other face edits | 96 | 54.17% | 75.00% | 23 | 57 | 2 | 14 |
| Probe | Screenshot | 48 | 45.83% | 68.75% | 11 | 28 | 5 | 4 |
| Probe | Copy-move | 48 | 54.17% | 56.25% | 14 | 18 | 4 | 12 |

Full pipeline timing on the local Mac includes face detection, gradients and preview encoding. It excludes HTTP, database and PDF work. Other checks ran concurrently during part of the test. Original median 1,037 ms and 95th percentile 1,160 ms. JPEG 80 median 1,145 ms and 95th percentile 2,319 ms.

## Application and storage

Run each command from the project root in its own terminal with the existing PostgreSQL service available.

```sh
.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
(cd frontend && npm run dev)
```

The project needs the existing local checkpoint, matching specialist JSON files in backend/weights/image/specialists, and local InsightFace assets for portrait routing. Weights and image datasets are ignored by Git. This setup uses research-only assets. Review the terms in the [training notes](specialists.md) before reuse.

POST /detect/image validates the upload and writes a file, detection summary and snapshot. SQLAlchemy adds the image_reports table on first use or through backend.database.init_db. Its primary key references the detection. The SQL transaction and file cleanup cover failures. Existing records keep their summaries. Only new reports can be reopened.

Authenticated GET /detect/image/{id} and GET /detect/image/{id}/report.pdf read the owner's saved snapshot. Downloads include previews and landmark coordinates. Treat them as sensitive. The database holds the snapshot, including previews, and the upload directory holds original files. The formatted PDF rounds values. JSON retains full precision. Deleting a detection cascades to its snapshot. Existing upload retention settings remain in effect.

## Reproduction

Use the existing project virtual environment. The [training notes](specialists.md) cover prior data preparation. Training replaces local classifier coefficients. Refitting a policy requires a new independent test if any decisions change. The release sampler resumes from local manifests. Only run sampling when these files are missing. The optional Chrome probes require playwright-core on NODE_PATH and a local Chrome installation.

```sh
.venv/bin/python -m backend.evaluation.sample_image_release
HF_HUB_OFFLINE=1 .venv/bin/python -m backend.evaluation.fit_image_policy
HF_HUB_OFFLINE=1 .venv/bin/python -m backend.evaluation.image_release
HF_HUB_OFFLINE=1 .venv/bin/python -m backend.evaluation.image_release_probes
.venv/bin/python -m unittest discover -s backend/tests/evaluation
HF_HUB_OFFLINE=1 .venv/bin/python -m unittest backend.tests.test_preprocessing backend.tests.test_image_inference backend.tests.test_image_delivery
(cd frontend && npm run lint && npm run build)
```

The delivery tests default to disposable SQLite. Set IMAGE_TEST_DATABASE_URL only for a dedicated PostgreSQL test database. Never point it at the user database.
