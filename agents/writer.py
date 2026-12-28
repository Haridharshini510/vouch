"""The writer turns passages into an answer where every claim carries a citation.

The claim is the source sentence itself, trimmed, not a paraphrase. That is a
deliberate limit: a paraphrase is where a writer invents things, and this
system's whole promise is that you can check every line of the answer against
a document.
"""

from __future__ import annotations

import re
from typing import Any

from agents.researcher import tokenize

MAX_CLAIMS = 3

REFUSAL = (
    "The documents provided do not answer this question. I am not going to guess."
)


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


class Writer:
    name = "writer"
    capabilities = ("compose",)
    allowed_actions = ("write_answer",)

    def __init__(self, identity: Any) -> None:
        self.identity = identity

    def handle(self, payload: dict[str, Any]) -> dict[str, Any]:
        question = payload.get("question", "")
        passages = payload.get("passages", [])

        if not passages or not payload.get("answerable", False):
            return {"answer": REFUSAL, "claims": [], "refused": True}

        question_tokens = set(tokenize(question))
        claims: list[dict[str, Any]] = []

        for passage in passages:
            candidates = _sentences(passage["text"])
            if not candidates:
                continue
            best = max(
                candidates, key=lambda s: len(question_tokens & set(tokenize(s)))
            )
            if not (question_tokens & set(tokenize(best))):
                continue
            claims.append(
                {
                    "text": best,
                    "citation": {"doc": passage["doc"], "para": passage["para"]},
                }
            )
            if len(claims) >= MAX_CLAIMS:
                break

        if not claims:
            return {"answer": REFUSAL, "claims": [], "refused": True}

        answer = " ".join(c["text"] for c in claims)
        return {"answer": answer, "claims": claims, "refused": False}
