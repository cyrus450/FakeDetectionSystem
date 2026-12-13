# Model reports

Start with the release notes for the task you want to evaluate. The JSON files contain measurements for the documented datasets. Private uploads and individual account exports stay outside this directory.

| Current release | How the decision works | Measurements |
| --- | --- | --- |
| Vision V3 | [Policy, training data and known weaknesses](image/v3.md) · [Specialists](image/specialists.md) | [Evaluation](image/v3.json) |
| English text v1.1 | [Passages, calibration and thresholds](text/release.md) | [Classification](text/evaluation.json) · [Document handling](text/documents.json) |

To compare releases, use the same data split and task. Read binary accuracy alongside the review count, the share of examples receiving a decision, and the mistakes among those decisions. A model can reduce mistakes by sending more cases to review. Edits, new generators, different languages and image compression can change performance.

## Earlier results and future work

- [First image release](image/release.md) and [independent holdout](image/independent-holdout.md)
- [Vision V2](image/v2.md)
- [Vision V3.1 plan](image/v3.1-plan.md) with future targets. Audio and video upgrades follow V3.1.

[Project overview](../README.md) · [Experiment code](../backend/evaluation) · [Local verification](../docs/operations.md#verification)
