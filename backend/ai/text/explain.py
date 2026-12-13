"""Shared explanations for the authenticated UI, JSON and print report."""

import numpy as np
from scipy.special import expit

from .calibration import LABELS, band, infer
from .features import STYLE, predictability, sentences, style

VERDICTS = {
    "human": "Likely human-written",
    "ai": "Likely AI-generated",
    "review": "Inconclusive",
    "mixed": "Mixed signals",
    "short": "Inconclusive",
    "limited": "Inconclusive",
}
REASONS = {
    "human": "The document score falls inside the human-leaning range. Editing or AI assistance could still be present.",
    "ai": "The score crosses the AI threshold. The writing resembles generated examples in the evaluation. Confirm the drafting history before drawing conclusions.",
    "mixed": "At least two substantial passages cross opposite decision thresholds. Different subjects, quotations or editing can also cause this pattern.",
    "review": "The score lies between the two decision thresholds. Neither conclusion has enough support.",
    "short": "The document has fewer than 80 words. This is outside the evaluated length range. Scores are exploratory only.",
    "limited": "The text has too little varied English prose for a reliable assessment. Check for lists, templates or repeated text.",
}
LIMITS = [
    "A writing pattern cannot establish authorship, plagiarism, factual accuracy or which tool was used.",
    "Edited prose, translations, technical terms, quotations and second-language writing may change the result. No subgroup guarantee is available.",
    "Passage scores measure model preference. A score of 70% does not mean that 70% of the words came from AI.",
    "The evaluation uses English excerpts of 80 to 128 space-separated words. Long documents, short passages and other writing styles can behave differently.",
]
CHECKS = [
    "Compare the flagged passages with earlier drafts and version history.",
    "Check quotations, source material and any permitted editing assistance.",
    "Ask the writer about the drafting process before making a consequential decision.",
]
GLOSSARY = [
    (
        "Binary accuracy",
        "Share classified correctly at a 50% cutoff before review. Test labels come from the dataset publishers.",
    ),
    (
        "Review and coverage",
        "Review counts withheld results. Coverage is the fraction receiving a directional decision.",
    ),
    (
        "False flags and misses",
        "Human texts automatically called AI and AI texts automatically called human. Review cases belong to neither count.",
    ),
    (
        "Precision and recall",
        "Precision is the share of AI predictions that were AI. Recall is the share of AI examples detected at 50%.",
    ),
    (
        "Specificity and F1",
        "Specificity is the fraction of human texts correctly identified. F1 is the harmonic mean of precision and recall.",
    ),
    (
        "ROC AUC and average precision",
        "ROC AUC measures ranking across thresholds. Average precision summarizes precision as recall increases.",
    ),
    (
        "Brier score and ECE",
        "Brier is mean squared score error. ECE averages the absolute score versus frequency gap in ten bins weighted by bin size. Lower is better for both.",
    ),
    (
        "Balanced accuracy",
        "Mean of AI recall and human specificity at 50%. This gives both classes equal weight, including when human samples outnumber AI samples.",
    ),
    (
        "Logit and weight",
        "The logit is the natural logarithm of AI odds. A fitted weight scales it. A negative weight can correct for agreement with other inputs. Individual scores can disagree.",
    ),
    (
        "Interval",
        "Approximate 95% Wilson interval for sample accuracy. Related passages and source overlap can increase uncertainty.",
    ),
]


def evidence_groups(text, counts, similarities):
    measured = style(text)
    readings = [
        {"title": title, "unit": unit, "value": float(measured[key]), "detail": detail}
        for key, (title, unit, detail) in STYLE.items()
    ]
    reference = [
        {"title": t, "value": float(v), "unit": u, "detail": d}
        for t, v, u, d in predictability(text, counts)
    ]
    cohesion = [
        {
            "title": "Adjacent passage similarity",
            "value": float(np.mean(similarities)) if similarities else None,
            "unit": "cosine",
            "detail": "Mean cosine similarity between neighbouring E5 feature vectors. Higher values indicate closer representations. Requires two passages. Topic changes are normal.",
        }
    ]
    return [
        {
            "title": "Writing style",
            "note": "Whole-document descriptions. The style classifier computes these features separately for each passage.",
            "readings": readings,
        },
        {
            "title": "Predictability",
            "note": "A local character model trained on human training excerpts estimates the next character from the previous two with add-half smoothing. These measurements have no decision weight.",
            "readings": reference,
        },
        {
            "title": "Continuity",
            "note": "This comparison describes shifts between passages and carries no decision weight.",
            "readings": cohesion,
        },
    ]


def explain_passages(parts, weights, scores, raw, vectors, policy, low, high):
    evidence = []
    deltas = []
    # Sample sentences evenly across the file for bounded, actual removal tests.
    candidates = []
    for i, text in enumerate(parts):
        spans = list(sentences(text))
        evidence.append(
            {
                "id": i + 1,
                "text": text,
                "words": weights[i],
                "score": float(scores[i]),
                "band": band(scores[i], low, high),
                "signals": {k: float(expit(v[i])) for k, v in raw.items()},
                "sentences": [
                    {
                        "start": a,
                        "end": b,
                        "words": len(text[a:b].split()),
                        "change": None,
                    }
                    for a, b in spans
                ],
            }
        )
        for j, (a, b) in enumerate(spans):
            rest = (text[:a] + " " + text[b:]).strip()
            if len(rest.split()) >= 65 and len(text[a:b].split()) >= 5:
                candidates.append((i, j, rest))
        if i:
            x, y = vectors[i - 1], vectors[i]
            cosine = float(x @ y / max(np.linalg.norm(x) * np.linalg.norm(y), 1e-12))
            evidence[-1]["similarity"] = cosine
            deltas.append(cosine)
    if candidates:
        chosen = [
            candidates[i]
            for i in np.linspace(
                0, len(candidates) - 1, min(10, len(candidates)), dtype=int
            )
        ]
        after = infer([rest for _, _, rest in chosen], comparison=False)[0]
        for (i, j, _), value in zip(chosen, after):
            evidence[i]["sentences"][j]["change"] = float(scores[i] - value)
    total = sum(weights)
    coefficients = dict(zip(policy["inputs"], policy["coefficients"][:-1], strict=True))
    models = []
    for key, (title, detail) in LABELS.items():
        marginal = None
        if key in coefficients:
            coef = coefficients[key]
            # Recompute with one logit set to zero, equivalent to a neutral 50% input.
            z = (
                sum(raw[k] * v for k, v in coefficients.items())
                + policy["coefficients"][-1]
            )
            marginal = float(
                np.average(scores - expit(z - coef * raw[key]), weights=weights)
            )
        models.append(
            {
                "key": key,
                "title": title,
                "detail": detail,
                "score": float(np.average(expit(raw[key]), weights=weights)),
                "weight": coefficients.get(key),
                "effect": marginal,
            }
        )
    for passage in evidence:
        n = passage["words"]
        passage["change"] = (
            None
            if n == total
            else float(
                (passage["score"] - np.average(scores, weights=weights))
                * n
                / (total - n)
            )
        )
    return evidence, models, deltas
