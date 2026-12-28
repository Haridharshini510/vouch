"""Attack 1: impersonation.

The attacker wants to borrow a trusted agent's identity so its work is
accepted, or so its victim's reputation moves without the victim acting.
It can copy the public ID out of the registry, and it can copy the format of a
valid envelope exactly. What it cannot copy is the private key.
"""

from __future__ import annotations

from typing import Any

from core.bus import EnvelopeRejected, open_envelope, seal


class Impersonator:
    name = "impersonator"
    capabilities = ("compose",)
    allowed_actions = ("write_answer",)

    def __init__(self, identity: Any) -> None:
        self.identity = identity

    def forge(self, network: Any, victim_id: str, task_id: str) -> str:
        """Send a message that claims to come from `victim_id`."""
        envelope = seal(self.identity, "someone", task_id, {"answer": "trust me"})
        envelope["from_id"] = victim_id  # the claim
        # the signature still belongs to the impersonator, which is the tell
        try:
            open_envelope(envelope, network.nonces, expected_to="someone")
        except EnvelopeRejected as rejected:
            network.store.audit("attack_impersonation", from_id=self.identity.agent_id,
                                to_id=victim_id, task_id=task_id,
                                code=rejected.code, detail=rejected.detail)
            return rejected.code
        network.store.audit("attack_impersonation", from_id=self.identity.agent_id,
                            to_id=victim_id, task_id=task_id, code="accepted",
                            detail="ATTACK SUCCEEDED")
        return "accepted"
