# Image upgrade checkpoint

> Historical checkpoint. The [current image report and decision policy](../../reports/image/release.md) supersedes the image guidance below.

## Phase 1 complete

- Added reviewed image-manifest validation, hash verification, deterministic group-isolated splitting, and split leakage checks.
- Tests passed: `test_manifest`, `test_splits`, `test_image_benchmark` (6 tests).
- No reviewed labelled benchmark is present, so no image-model metrics were run.

## Phase 2 complete

- Added an adapter for numeric signals already returned by the image pipeline: classifier, ELA, JPEG, noise, and usable face quality/geometry aggregates.
- Added a validation-only ablation runner with reproducible JSON output.
- Tests passed: `test_image_features`, `test_image_ablation` (2 tests).
- No reviewed labelled benchmark is present, so no ablation metrics were run against project data.

## Phase 3 complete

- Added deterministic Logistic Regression and Random Forest fusion candidates trained only on the train split.
- Added validation-only candidate/threshold selection, held-out evaluation helpers, shared score-map comparison, and optional non-production artifact export.
- Tests passed: `test_image_fusion` (2 tests).
- No learned model artifact was trained or saved from project data.

## Phase 4 complete

- Added validation-fitted Platt and isotonic calibration candidates, Brier score, expected calibration error, validation threshold selection, and held-out score evaluation helpers.
- Tests passed: `test_image_calibration` (2 tests); full evaluation suite passed after completion (18 tests).
- No reviewed labelled benchmark is present, so no classifier, handcrafted, learned-fusion, or calibrated-fusion metrics were generated from project data.

## Next step

Provide a reviewed labelled image manifest, generate existing-pipeline features offline, run validation ablations, then train/select/calibrate fusion and evaluate once on test data.
