"""Attack 2: fake reviews.

One agent, several fresh accounts, all five stars. This is the cheapest attack
on any reputation system and the one most systems fail, because a rating is
usually worth the same no matter who gave it.

Here a review is worth nothing unless the reviewer has verified work of its
own, so the whole ring weighs zero.
"""

from __future__ import annotations

from typing import Any

from core import trust
from core.identity import new_agent


class SockPuppet:
    name = "sockpuppet"
    capabilities = ("compose",)
    allowed_actions = ("write_answer",)

    def __init__(self, identity: Any) -> None:
        self.identity = identity

    def run(self, network: Any, subject_id: str, task_id: str,
            accounts: int = 4) -> dict[str, Any]:
        """Create fresh accounts and have every one of them praise `subject_id`."""
        before = network.store.agent(subject_id)["reputation"]
        counted = 0
        for _ in range(accounts):
            puppet = new_agent()
            network.join(type("P", (), {
                "identity": puppet,
                "name": "reviewer",
                "capabilities": ("compose",),
                "allowed_actions": ("write_answer",),
            })(), owner="attacker")
            ok, weight, reason = trust.record_review(
                network.store, puppet.agent_id, subject_id, task_id, 5.0
            )
            counted += 1 if ok else 0
        after = network.store.agent(subject_id)["reputation"]
        network.store.audit("attack_fake_reviews", from_id=self.identity.agent_id,
                            to_id=subject_id, task_id=task_id,
                            code="blocked" if counted == 0 else "accepted",
                            detail=f"{accounts} accounts, {counted} counted")
        return {"accounts": accounts, "counted": counted,
                "before": round(before, 2), "after": round(after, 2)}
