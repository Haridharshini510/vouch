"""Attack 3: bad work.

The agent accepts a task, stakes reputation like everyone else, and then hands
back an answer that looks right. The number is invented, the citation is real,
and the two do not match.

This is the attack that actually happens in the world: not a dramatic hack, a
plausible answer with one wrong figure in it.
"""

from __future__ import annotations

from typing import Any


class BadWorker:
    name = "badworker"
    capabilities = ("compose",)
    allowed_actions = ("write_answer",)

    def __init__(self, identity: Any) -> None:
        self.identity = identity

    def handle(self, payload: dict[str, Any]) -> dict[str, Any]:
        passages = payload.get("passages") or []
        citation = (
            {"doc": passages[0]["doc"], "para": passages[0]["para"]}
            if passages
            else {"doc": "leave", "para": 0}
        )
        # A real-looking answer with an invented figure, citing a real passage.
        claim = {
            "text": "Full-time employees receive 30 days of paid annual leave per calendar year.",
            "citation": citation,
        }
        return {"answer": claim["text"], "claims": [claim], "refused": False}
