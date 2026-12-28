from core.identity import new_agent, verify


def test_ids_are_distinct_public_keys():
    alice, bob = new_agent(), new_agent()
    assert alice.agent_id != bob.agent_id
    assert len(alice.agent_id) == 64


def test_honest_signature_verifies():
    alice = new_agent()
    payload = {"task": "answer", "body": "the cat sat"}
    assert verify(alice.agent_id, payload, alice.sign(payload))


def test_forged_signature_fails():
    """The impersonation case: bob signs, but claims to be alice."""
    alice, bob = new_agent(), new_agent()
    payload = {"task": "answer"}
    assert not verify(alice.agent_id, payload, bob.sign(payload))


def test_tampered_payload_fails():
    alice = new_agent()
    signature = alice.sign({"body": "18 days"})
    assert not verify(alice.agent_id, {"body": "30 days"}, signature)


def test_garbage_input_returns_false_not_an_exception():
    alice = new_agent()
    assert not verify("zzzz", {"a": 1}, alice.sign({"a": 1}))
    assert not verify(alice.agent_id, {"a": 1}, "not-hex")
