"""The envelope every agent message travels in.

Nothing in this system passes a bare dict between agents. Everything is an
envelope: who sent it, who it is for, which task it belongs to, a nonce, a
timestamp, the payload, and a signature over all of it.

Three attacks die here rather than in a policy check:

* Impersonation, because the signature has to verify against the sender's ID.
* Replay, because every nonce may only be spent once.
* Re-addressing, because the recipient is inside the signature, so a message
  lifted from one conversation cannot be replayed into another.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Any

from core.identity import Identity, verify

MAX_SKEW_SECONDS = 120.0
REQUIRED_FIELDS = ("from_id", "to_id", "task_id", "nonce", "ts", "payload", "sig")


class EnvelopeRejected(Exception):
    """Raised when an envelope must not be trusted. `code` is short and loggable."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail

    def __str__(self) -> str:
        return f"{self.code}: {self.detail}" if self.detail else self.code


@dataclass
class NonceCache:
    """Remembers every nonce seen, so a replayed envelope is caught.

    Pruning is by age: a nonce older than the skew window can no longer pass
    the timestamp check anyway, so there is nothing to gain by remembering it.
    """

    max_age_seconds: float = MAX_SKEW_SECONDS * 2

    def __post_init__(self) -> None:
        self._seen: dict[str, float] = {}

    def _prune(self, now: float) -> None:
        cutoff = now - self.max_age_seconds
        self._seen = {n: t for n, t in self._seen.items() if t >= cutoff}

    def spend(self, nonce: str, now: float | None = None) -> None:
        """Record a nonce, or raise if it has been used before."""
        now = time.time() if now is None else now
        self._prune(now)
        if nonce in self._seen:
            raise EnvelopeRejected("replayed_nonce", f"nonce {nonce[:8]} already used")
        self._seen[nonce] = now


def _signed_body(envelope: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in envelope.items() if k != "sig"}


def seal(
    identity: Identity,
    to_id: str,
    task_id: str,
    payload: Any,
    *,
    now: float | None = None,
) -> dict[str, Any]:
    """Build and sign an envelope."""
    envelope: dict[str, Any] = {
        "from_id": identity.agent_id,
        "to_id": to_id,
        "task_id": task_id,
        "nonce": uuid.uuid4().hex,
        "ts": time.time() if now is None else now,
        "payload": payload,
    }
    envelope["sig"] = identity.sign(_signed_body(envelope))
    return envelope


def open_envelope(
    envelope: dict[str, Any],
    nonces: NonceCache,
    *,
    expected_to: str | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    """Validate an envelope and return its payload, or raise EnvelopeRejected.

    Order matters for a readable audit log: cheap structural checks first, then
    the signature, then freshness, then replay. The signature is checked before
    the nonce is spent so a forger cannot burn a victim's nonces.
    """
    missing = [f for f in REQUIRED_FIELDS if f not in envelope]
    if missing:
        raise EnvelopeRejected("missing_field", ", ".join(missing))

    if expected_to is not None and envelope["to_id"] != expected_to:
        raise EnvelopeRejected(
            "wrong_recipient", f"addressed to {envelope['to_id'][:8]}"
        )

    if not verify(envelope["from_id"], _signed_body(envelope), envelope["sig"]):
        raise EnvelopeRejected(
            "bad_signature", f"sender {envelope['from_id'][:8]} did not sign this"
        )

    now = time.time() if now is None else now
    if abs(now - float(envelope["ts"])) > MAX_SKEW_SECONDS:
        raise EnvelopeRejected("stale_timestamp", "outside the freshness window")

    nonces.spend(envelope["nonce"], now)
    return envelope["payload"]
