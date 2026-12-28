import time

import pytest

from core.bus import EnvelopeRejected, NonceCache, open_envelope, seal
from core.identity import new_agent


def test_honest_envelope_opens():
    alice, bob = new_agent(), new_agent()
    envelope = seal(alice, bob.agent_id, "task-1", {"claim": "x"})
    assert open_envelope(envelope, NonceCache(), expected_to=bob.agent_id) == {"claim": "x"}


def test_replay_is_rejected():
    alice, bob = new_agent(), new_agent()
    cache = NonceCache()
    envelope = seal(alice, bob.agent_id, "task-1", {})
    open_envelope(envelope, cache)
    with pytest.raises(EnvelopeRejected) as caught:
        open_envelope(envelope, cache)
    assert caught.value.code == "replayed_nonce"


def test_impersonation_is_rejected():
    alice, bob, mallory = new_agent(), new_agent(), new_agent()
    envelope = seal(mallory, bob.agent_id, "task-2", {})
    envelope["from_id"] = alice.agent_id
    with pytest.raises(EnvelopeRejected) as caught:
        open_envelope(envelope, NonceCache())
    assert caught.value.code == "bad_signature"


def test_readdressed_envelope_is_rejected():
    alice, bob, mallory = new_agent(), new_agent(), new_agent()
    envelope = seal(alice, bob.agent_id, "task-1", {})
    envelope["to_id"] = mallory.agent_id
    with pytest.raises(EnvelopeRejected) as caught:
        open_envelope(envelope, NonceCache())
    assert caught.value.code == "bad_signature"


def test_stale_envelope_is_rejected():
    alice, bob = new_agent(), new_agent()
    old = seal(alice, bob.agent_id, "task-3", {}, now=time.time() - 10_000)
    with pytest.raises(EnvelopeRejected) as caught:
        open_envelope(old, NonceCache())
    assert caught.value.code == "stale_timestamp"


def test_missing_field_is_rejected():
    alice, bob = new_agent(), new_agent()
    envelope = seal(alice, bob.agent_id, "task-1", {})
    del envelope["nonce"]
    with pytest.raises(EnvelopeRejected) as caught:
        open_envelope(envelope, NonceCache())
    assert caught.value.code == "missing_field"
