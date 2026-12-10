"""How alike two short texts are, by the content words they share.

A content word is any word but a stop word, lowercased, with markup and a
trailing plural s removed.
"""

import re

STOP_WORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "but",
        "by",
        "for",
        "from",
        "if",
        "in",
        "is",
        "it",
        "its",
        "no",
        "not",
        "of",
        "on",
        "or",
        "so",
        "than",
        "that",
        "the",
        "then",
        "this",
        "to",
        "when",
        "which",
        "while",
        "who",
        "with",
    ]
)
WORD = re.compile(r"[a-z0-9][a-z0-9_'-]*")
MARKUP = re.compile(r"[`*_]")
SHORTEST_PLURAL = 4


def singular(word: str) -> str:
    if len(word) >= SHORTEST_PLURAL and word.endswith("s"):
        return word if word.endswith("ss") else word[:-1]
    return word


def content_words(text: str | None) -> frozenset[str]:
    plain = MARKUP.sub(" ", (text or "").lower())
    return frozenset(
        singular(word) for word in WORD.findall(plain) if word not in STOP_WORDS
    )


def overlap(one: str | None, other: str | None) -> float:
    ours, theirs = content_words(one), content_words(other)
    shorter = min(len(ours), len(theirs))
    return len(ours & theirs) / shorter if shorter else 0.0


def likeness(one: str | None, other: str | None) -> float:
    ours, theirs = content_words(one), content_words(other)
    every = ours | theirs
    return len(ours & theirs) / len(every) if every else 0.0
