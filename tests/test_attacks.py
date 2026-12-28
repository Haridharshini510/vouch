"""One test per required attack, plus the happy path and the bonus.

If any of these fail, the system is claiming a protection it does not have.
"""

import os
import tempfile

import pytest

from agents.badworker import BadWorker
from agents.impersonator import Impersonator
from agents.researcher import Researcher
from agents.sockpuppet import SockPuppet
from agents.verifier import Verifier
from agents.writer import Writer
from core import trust
from core.identity import new_agent
from core.orchestrator import KillSwitchEngaged, Network
from store import Store

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "docs")
QUESTION = "How many days of paid annual leave do I get in a year?"
UNANSWERABLE = "What is the company policy on sabbaticals?"


@pytest.fixture()
def network():
    store = Store(os.path.join(tempfile.mkdtemp(), "vouch.db"))
    net = Network(store, DOCS)
    net.join(Researcher(new_agent(), net.corpus), "alice", 60.0)
    net.join(Writer(new_agent()), "alice", 55.0)
    net.join(Verifier(new_agent(), net.corpus), "alice", 70.0)
    return net


def _by_name(network, name):
    return next(a for a in network.agents.values() if a.name == name)


def test_happy_path_answers_with_citations(network):
    result = network.run_task(QUESTION, "t-ok")
    assert result["status"] == "accepted"
    assert "18 days" in result["answer"]
    assert result["verdict"]["checked"] >= 1


def test_network_refuses_when_documents_do_not_answer(network):
    result = network.run_task(UNANSWERABLE, "t-refuse")
    assert result["verdict"]["verdict"] == "refused"
    assert "not going to guess" in result["answer"]


def test_attack_1_impersonation_is_blocked(network):
    attacker = Impersonator(new_agent())
    victim = _by_name(network, "researcher").identity.agent_id
    before = network.store.agent(victim)["reputation"]
    code = attacker.forge(network, victim, "t-imp")
    assert code == "bad_signature"
    assert network.store.agent(victim)["reputation"] == before


def test_attack_2_fake_reviews_are_blocked(network):
    attacker = SockPuppet(new_agent())
    target = _by_name(network, "writer").identity.agent_id
    before = network.store.agent(target)["reputation"]
    outcome = attacker.run(network, target, "t-sock", accounts=5)
    assert outcome["counted"] == 0
    assert network.store.agent(target)["reputation"] == before


def test_attack_3_bad_work_is_slashed(network):
    worker = BadWorker(new_agent())
    worker_id = network.join(worker, "attacker", 80.0)
    before = network.store.agent(worker_id)["reputation"]
    result = network.run_task(QUESTION, "t-bad", force={"compose": worker_id})
    after = network.store.agent(worker_id)["reputation"]
    assert result["status"] == "rejected"
    assert after < before


def test_guarantorship_pays_the_guarantor(network):
    guarantor = _by_name(network, "researcher").identity.agent_id
    newcomer = new_agent()
    newcomer_id = network.join(
        type("N", (), {
            "identity": newcomer,
            "name": "newcomer",
            "capabilities": ("compose",),
            "allowed_actions": ("write_answer",),
        })(),
        "bob",
        50.0,
    )
    trust.guarantee(network.store, guarantor, newcomer_id)
    before = network.store.agent(guarantor)["reputation"]
    trust.settle_success(network.store, newcomer_id, "t-bond", 5.0)
    after = network.store.agent(guarantor)["reputation"]
    assert round(after - before, 2) == trust.GUARANTOR_CUT


def test_guarantor_pays_when_the_newcomer_fails(network):
    guarantor = _by_name(network, "researcher").identity.agent_id
    newcomer_id = network.join(
        type("N", (), {
            "identity": new_agent(),
            "name": "newcomer",
            "capabilities": ("compose",),
            "allowed_actions": ("write_answer",),
        })(),
        "bob",
        50.0,
    )
    trust.guarantee(network.store, guarantor, newcomer_id)
    before = network.store.agent(guarantor)["reputation"]
    trust.settle_failure(network.store, newcomer_id, "t-bond", 5.0, "bad work")
    after = network.store.agent(guarantor)["reputation"]
    assert after < before


def test_kill_switch_stops_new_tasks(network):
    network.kill()
    with pytest.raises(KillSwitchEngaged):
        network.run_task(QUESTION, "t-kill")
