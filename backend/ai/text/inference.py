"""The same passage scorer powers direct calls, paste and all document uploads."""

import re
from functools import lru_cache
from time import perf_counter

from .calibration import assets, decide, infer
from .explain import (
    CHECKS,
    GLOSSARY,
    LIMITS,
    REASONS,
    VERDICTS,
    evidence_groups,
    explain_passages,
)
from .features import WORDS
from .preprocessing import segment, text_preprocessor

MAX_WORDS = 12000
MAX_CHARS = 100000


class UnsupportedText(ValueError):
    pass


@lru_cache
def language_model():
    from langid.langid import LanguageIdentifier, model

    return LanguageIdentifier.from_modelstring(model, norm_probs=True)


def validate(text):
    if not text:
        raise UnsupportedText("The document contains no readable text.")
    if len(text) > MAX_CHARS or len(text.split()) > MAX_WORDS:
        raise UnsupportedText(
            "Use up to 12,000 words and 100,000 characters. No text was truncated."
        )
    words = WORDS.findall(text.casefold())
    if sum(any(c.isalpha() for c in w) for w in words) < 5:
        raise UnsupportedText("Include at least five words of readable English prose.")
    letters = [c for c in text if c.isalpha()]
    if sum(c.isascii() for c in letters) < 0.85 * len(letters):
        raise UnsupportedText("This release supports English prose only.")
    # Check the document and long sections independently to avoid scoring non-English tails.
    for part in [text] + (
        [text[i : i + 2500] for i in range(0, len(text), 2500) if len(text) - i >= 700]
        if len(text) > 3000
        else []
    ):
        language, _ = language_model().classify(part)
        if language != "en" and len(part.split()) >= 20:
            raise UnsupportedText(
                "English prose could not be verified throughout the document. Other languages are unsupported."
            )
    return words


class TextInference:
    def analyze(self, source):
        started = perf_counter()
        text = text_preprocessor.clean_text(source)
        words = validate(text)
        spans = segment(text)
        parts = [text[a:b] for a, b, _ in spans]
        weights = [n for _, _, n in spans]
        evaluation, artifacts = assets()
        policy = evaluation["candidates"][evaluation["selected"]]
        scores, raw, vectors, tokens = infer(parts)
        low, high = evaluation["low"], evaluation["high"]
        state, p = decide(scores, weights, low, high)
        if sum(weights) < 80:
            state = "short"
        elif len(set(words)) < 25 or sum(c.isalpha() for c in text) < 0.45 * len(text):
            state = "limited"
        passages, models, similarities = explain_passages(
            parts, weights, scores, raw, vectors, policy, low, high
        )
        metrics = evidence_groups(text, artifacts["counts"], similarities)
        strongest = max(
            (m for m in models if m["effect"] is not None),
            key=lambda m: abs(m["effect"]),
        )
        effect = strongest["effect"]
        reason = (
            f"Setting the score for {strongest['title']} to 50% "
            f"{'lowers' if effect > 0 else 'raises'} the document AI score by {abs(effect) * 100:.2f} percentage points. "
            "Effects depend on the other inputs and do not add up to the final score."
        )
        prediction = {"ai": "Fake", "human": "Real"}.get(state, "Inconclusive")
        challenge = evaluation["heldout"]["TextSight"]
        flagged = round(challenge["ai"] * challenge["ai_recall"])
        checked = challenge["ai"] - flagged - challenge["misses"]
        benchmark_note = (
            f"On the independent TextSight check, the system flagged {flagged} of {challenge['ai']} AI excerpts, "
            f"sent {checked} for review and classified {challenge['misses']} as human. "
            f"It also flagged {challenge['false_flags']} of {challenge['human']} human excerpts as AI."
        )
        elapsed = round((perf_counter() - started) * 1000)
        return {
            "kind": "text",
            "version": evaluation["version"],
            "prediction": prediction,
            "confidence": max(p, 1 - p),
            "decision": {
                "state": state,
                "label": VERDICTS[state],
                "reason": REASONS[state],
                "effect": reason,
                "ai_score": p,
                "human_score": 1 - p,
                "low": low,
                "high": high,
                "manual_review": prediction == "Inconclusive",
                "benchmark_note": benchmark_note,
            },
            "metadata": {
                "words": sum(weights),
                "characters": len(text),
                "paragraphs": len(re.split(r"\n\s*\n", text)),
                "sentences": sum(len(r["sentences"]) for r in passages),
                "minutes": (sum(weights) + 219) // 220,
                "tokens": tokens,
                "analysis_ms": elapsed,
                "language": "English" if sum(weights) >= 20 else "Too short to verify",
                "passages": len(passages),
                "covered_words": sum(len(t.split()) for t in parts),
            },
            "models": models,
            "passages": passages,
            "measurements": metrics,
            "method": {
                "name": evaluation["selected"],
                "intercept": policy["coefficients"][-1],
                "formula": "For each passage, multiply each selected model logit by its fitted coefficient, add the intercept, then apply the sigmoid function. The document AI score averages passage scores weighted by word count.",
                "rule": "The decision uses two thresholds fitted on a separate sample. Opposite strong passages of at least 80 words trigger mixed signals. Short or low-information text requires review.",
                "removal": "Passage changes compare the full score with the weighted average without that passage. Sentence changes compare the passage score before and after removing that sentence and running the model again. Positive changes mean inclusion raised the AI score. Up to ten eligible sentences are tested, keeping 65 words of context.",
            },
            "evaluation": evaluation,
            "glossary": GLOSSARY,
            "limitations": LIMITS,
            "checks": CHECKS,
        }

    def predict(self, text):
        result = self.analyze(text)
        return {
            "prediction": result["prediction"].lower(),
            "confidence": result["confidence"],
            "confidence_percent": round(result["confidence"] * 100, 2),
            "report": result,
        }


text_inference = TextInference()
