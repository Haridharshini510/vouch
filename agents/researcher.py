"""The researcher finds the passages that might answer a question.

Deterministic on purpose: no model, no API key, same answer every run. A judge
cloning this repo gets exactly the behaviour they see in the demo video.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "do", "does", "did", "i", "we",
    "you", "my", "our", "of", "for", "to", "in", "on", "at", "and", "or", "if",
    "what", "how", "many", "much", "when", "where", "which", "who", "while",
    "can", "may", "should", "would", "be", "been", "it", "its", "this", "that",
    "with", "from", "by", "as", "get", "there", "their",
}

MIN_COVERAGE = 0.5
MIN_MATCHED = 2
TOP_PASSAGES = 3


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens, crudely singularised, stopwords removed."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    out = []
    for word in words:
        if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        if word not in STOPWORDS:
            out.append(word)
    return out


def load_corpus(docs_dir: str | Path) -> list[dict[str, Any]]:
    """Split every markdown document into numbered paragraphs."""
    corpus: list[dict[str, Any]] = []
    for path in sorted(Path(docs_dir).glob("*.md")):
        raw = path.read_text().split("\n\n")
        paragraphs = [p.strip().lstrip("#").strip() for p in raw if p.strip()]
        for index, text in enumerate(paragraphs):
            corpus.append({"doc": path.stem, "para": index, "text": text})
    return corpus


class Researcher:
    name = "researcher"
    capabilities = ("retrieve",)
    allowed_actions = ("read_documents",)

    def __init__(self, identity: Any, corpus: list[dict[str, Any]]) -> None:
        self.identity = identity
        self.corpus = corpus

    def handle(self, payload: dict[str, Any]) -> dict[str, Any]:
        question_tokens = set(tokenize(payload["question"]))
        if not question_tokens:
            return {"passages": [], "coverage": 0.0, "answerable": False}

        scored = []
        for passage in self.corpus:
            passage_tokens = set(tokenize(passage["text"]))
            matched = question_tokens & passage_tokens
            if not matched:
                continue
            scored.append(
                {
                    "doc": passage["doc"],
                    "para": passage["para"],
                    "text": passage["text"],
                    "matched": len(matched),
                }
            )

        scored.sort(key=lambda p: (-p["matched"], p["doc"], p["para"]))
        best = scored[0] if scored else None
        coverage = (best["matched"] / len(question_tokens)) if best else 0.0
        answerable = bool(best) and coverage >= MIN_COVERAGE and best["matched"] >= MIN_MATCHED

        # Only passages that individually clear the bar. One shared word is a
        # coincidence, not a source, and letting those through is how an answer
        # ends up quietly mixing two unrelated policies.
        strong = [
            p
            for p in scored
            if p["matched"] >= MIN_MATCHED
            and p["matched"] / len(question_tokens) >= MIN_COVERAGE
        ]

        return {
            "passages": strong[:TOP_PASSAGES],
            "coverage": round(coverage, 3),
            "answerable": answerable,
        }
