"""Auditable English style measurements and an optional character language model."""

import math
import re
import string
import zlib
from collections import Counter

import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer

WORDS = re.compile(r"[^\W_]+(?:['’\-][^\W_]+)*", re.UNICODE)
BREAK = re.compile(r"""(?<=[.!?])(?:["'’”)]*)\s+|\n+""")
FUNCTION = {
    "a",
    "an",
    "the",
    "in",
    "on",
    "of",
    "from",
    "for",
    "at",
    "by",
    "with",
    "about",
    "to",
    "and",
    "or",
    "but",
    "if",
    "so",
    "as",
    "that",
    "which",
    "who",
    "is",
    "are",
    "was",
    "were",
    "it",
    "this",
    "these",
    "those",
}
TRANSITION = {
    "moreover",
    "furthermore",
    "thus",
    "therefore",
    "however",
    "nevertheless",
    "consequently",
    "additionally",
    "finally",
    "meanwhile",
    "hence",
    "similarly",
}
STYLE = {
    "mean_length": (
        "Sentence length",
        "words",
        "Average word count across sentence-like units. Dialogue, headings and abbreviations can change this.",
    ),
    "burst": (
        "Length variation",
        "ratio",
        "Standard deviation of sentence length divided by its mean. A low value means more uniform lengths.",
    ),
    "word_length": (
        "Word length",
        "characters",
        "Average letters or digits per word. Technical vocabulary often raises it.",
    ),
    "diversity": (
        "Vocabulary diversity",
        "%",
        "Mean share of distinct lowercased words in consecutive blocks of 50. A short final block may increase it.",
    ),
    "function": (
        "Function words",
        "%",
        "Fraction matching a fixed list of common articles, connectors, auxiliaries and prepositions.",
    ),
    "transitions": (
        "Transitions",
        "%",
        "Share of words matching a small connector list. These are common in formal writing by people too.",
    ),
    "passive": (
        "Possible passives",
        "per 100 words",
        "Forms of be followed by words ending in ed or en. This rough pattern can miss or overcount passive verbs.",
    ),
    "trigrams": (
        "Repeated phrases",
        "%",
        "Share of three-word sequences that have appeared earlier. Repeated terms can be intentional.",
    ),
    "punctuation": (
        "Punctuation",
        "per 100 words",
        "Count of common punctuation marks per 100 words. Formatting and quotations affect it.",
    ),
    "digits": (
        "Numeric characters",
        "%",
        "Share of non-space characters that are digits. Tables and citations can dominate this measurement.",
    ),
    "entropy": (
        "Vocabulary entropy",
        "bits",
        "Shannon entropy of the observed word frequencies. Higher values indicate a less concentrated distribution.",
    ),
    "compression": (
        "Compression ratio",
        "ratio",
        "Compressed UTF-8 size divided by the original size. Repetition generally lowers this ratio.",
    ),
    "readability": (
        "Reading ease",
        "index",
        "Flesch estimate using vowel groups for syllables. Higher generally means simpler prose. Names and technical terms can distort it.",
    ),
}
HASHER = HashingVectorizer(
    analyzer="char",
    ngram_range=(3, 5),
    n_features=65536,
    alternate_sign=True,
    norm="l2",
    lowercase=True,
    dtype=np.float64,
)


def sentences(text):
    start = 0
    for match in BREAK.finditer(text):
        end = match.end()
        if text[start:end].strip():
            yield start, end
            start = end
    if text[start:].strip():
        yield start, len(text)


def clean_line(text):
    return " ".join(text.split())


def style(text):
    text = clean_line(text)
    words = WORDS.findall(text.casefold())
    n = max(len(words), 1)
    lengths = [len(WORDS.findall(text[a:b])) for a, b in sentences(text)] or [0]
    avg = sum(lengths) / len(lengths)
    std = math.sqrt(sum((x - avg) ** 2 for x in lengths) / len(lengths))
    frequencies = Counter(words)
    blocks = [words[i : i + 50] for i in range(0, len(words), 50)]
    data = text.encode()
    syllables = sum(
        max(
            1,
            len(re.findall(r"[aeiouy]+", w))
            - int(w.endswith("e") and not w.endswith("le")),
        )
        for w in words
    )
    return {
        "mean_length": avg,
        "burst": std / max(1, avg),
        "word_length": sum(map(len, words)) / n,
        "diversity": 100
        * sum(len(set(b)) / len(b) for b in blocks)
        / max(len(blocks), 1),
        "function": 100 * sum(w in FUNCTION for w in words) / n,
        "transitions": 100 * sum(w in TRANSITION for w in words) / n,
        "passive": 100
        * len(
            re.findall(
                r"\b(?:be|am|is|are|was|were|been|being)\s+\w+(?:ed|en)\b",
                text,
                re.IGNORECASE,
            )
        )
        / n,
        "trigrams": 100 * (1 - len(set(zip(words, words[1:], words[2:]))) / (n - 2))
        if n >= 3
        else 0,
        "punctuation": 100 * sum(c in ".,;:!?()–—" for c in text) / n,
        "digits": 100
        * sum(c.isdigit() for c in text)
        / max(1, len(text.replace(" ", ""))),
        "entropy": -sum(c / n * math.log2(c / n) for c in frequencies.values()),
        "compression": len(zlib.compress(data)) / max(len(data), 1),
        "readability": 206.835 - 1.015 * avg - 84.6 * syllables / n,
    }


def matrix(texts):
    return np.array([list(style(t).values()) for t in texts])


# Fixed alphabet. A transparent reference for predictability, never an authorship vote.
ALPHABET = string.ascii_lowercase + " 0.,!?'-~"
INDEX = {c: i for i, c in enumerate(ALPHABET)}


def char_ids(text):
    return np.array(
        [
            INDEX.get("0" if c.isdigit() else c, len(INDEX) - 1)
            for c in clean_line(text).lower()
        ],
        dtype=int,
    )


def char_counts(texts):
    counts = np.zeros((len(INDEX),) * 3, dtype=np.int32)
    for text in texts:
        a = char_ids(text)
        np.add.at(counts, (a[:-2], a[1:-1], a[2:]), 1)
    return counts


def predictability(text, counts):
    a = char_ids(text)
    if len(a) < 3:
        return []
    # Add-half smoothing of next-character counts given the preceding pair.
    rows = counts[a[:-2], a[1:-1]].astype(float) + 0.5
    rows /= rows.sum(axis=1, keepdims=True)
    p = rows[np.arange(len(rows)), a[2:]]
    log = np.log2(p)
    return [
        (
            "Character perplexity",
            2 ** (-log.mean()),
            "choices",
            "Effective number of choices per character after the previous two. More predictable sequences have lower values.",
        ),
        (
            "Log likelihood",
            log.mean(),
            "bits / character",
            "Mean log base 2 probability of observed characters. Values closer to zero indicate higher predictability.",
        ),
        (
            "Predictive entropy",
            -(rows * np.log2(rows)).sum(axis=1).mean(),
            "bits",
            "Average uncertainty of the reference distribution before the next character was seen.",
        ),
        (
            "Mean character rank",
            1 + (rows > p[:, None]).sum(axis=1).mean(),
            "rank",
            "One plus the mean number of choices the reference considered more likely. Rank one is the most expected.",
        ),
        (
            "Probability variance",
            p.var(),
            "variance",
            "Variation in probability assigned to observed characters. Names, spelling and numbers can change this.",
        ),
    ]
