"""The verifier decides whether the work is good enough to be paid for.

Two rules, both mechanical, both explainable to a judge in one sentence:

1. The cited passage must exist.
2. Every number in a claim must appear in the passage it cites, and the claim
   must share most of its meaningful words with that passage.

Rule 2 is the one that catches fabrication. A confident answer with an invented
figure fails here, which is the failure that actually costs people money.
"""

from __future__ import annotations

import re
from typing import Any

from agents.researcher import tokenize

MIN_OVERLAP = 0.6


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)?", text))


def _find_passage(corpus: list[dict[str, Any]], doc: str, para: int) -> dict[str, Any] | None:
    for passage in corpus:
        if passage["doc"] == doc and passage["para"] == para:
            return passage
    return None


class Verifier:
    name = "verifier"
    capabilities = ("verify",)
    allowed_actions = ("read_documents", "score_work")

    def __init__(self, identity: Any, corpus: list[dict[str, Any]]) -> None:
        self.identity = identity
        self.corpus = corpus

    def handle(self, payload: dict[str, Any]) -> dict[str, Any]:
        if payload.get("refused"):
            return {
                "verdict": "refused",
                "checked": 0,
                "unsupported": [],
                "note": "the network declined to answer rather than guess",
            }

        claims = payload.get("claims", [])
        if not claims:
            return {
                "verdict": "rejected",
                "checked": 0,
                "unsupported": ["no claims and no refusal"],
                "note": "empty work is not acceptable work",
            }

        unsupported: list[str] = []
        for claim in claims:
            citation = claim.get("citation", {})
            passage = _find_passage(
                self.corpus, citation.get("doc", ""), citation.get("para", -1)
            )
            if passage is None:
                unsupported.append(f"cited passage not found: {claim['text'][:60]}")
                continue

            claim_tokens = set(tokenize(claim["text"]))
            passage_tokens = set(tokenize(passage["text"]))
            overlap = (
                len(claim_tokens & passage_tokens) / len(claim_tokens)
                if claim_tokens
                else 0.0
            )
            if overlap < MIN_OVERLAP:
                unsupported.append(
                    f"claim does not match its source ({overlap:.0%}): {claim['text'][:60]}"
                )
                continue

            invented = _numbers(claim["text"]) - _numbers(passage["text"])
            if invented:
                unsupported.append(
                    f"figures not in the source {sorted(invented)}: {claim['text'][:60]}"
                )

        verdict = "accepted" if not unsupported else "rejected"
        return {
            "verdict": verdict,
            "checked": len(claims),
            "unsupported": unsupported,
            "note": "every claim traced to its source" if not unsupported else "",
        }
