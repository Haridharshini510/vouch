"""Agent identity.

An agent's ID *is* its Ed25519 public key, hex encoded. There is no directory
of trusted keys anywhere in this system, and that is the point: a sender is
whoever can produce a signature that verifies against the ID it claims. That
is arithmetic, not a lookup somebody can tamper with.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


def canonical_bytes(payload: Any) -> bytes:
    """The single serialisation that both signer and verifier hash over.

    Key order and whitespace must be identical on both sides, so we never sign
    a repr or a plain str(dict).
    """
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


@dataclass(frozen=True)
class Identity:
    """A keypair plus the ID derived from it."""

    agent_id: str
    private_key: Ed25519PrivateKey

    def sign(self, payload: Any) -> str:
        return self.private_key.sign(canonical_bytes(payload)).hex()


def new_agent() -> Identity:
    """Generate a fresh agent. The ID is the raw public key, hex encoded."""
    private_key = Ed25519PrivateKey.generate()
    public_raw = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return Identity(agent_id=public_raw.hex(), private_key=private_key)


def verify(agent_id: str, payload: Any, signature_hex: str) -> bool:
    """True only if `signature_hex` was made by the private key behind `agent_id`.

    The public key is reconstructed from the claimed ID itself. Nothing is
    looked up, so there is no table to poison.
    """
    try:
        public_key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(agent_id))
        public_key.verify(bytes.fromhex(signature_hex), canonical_bytes(payload))
        return True
    except (InvalidSignature, ValueError):
        return False
