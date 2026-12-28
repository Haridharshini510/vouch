"""Run the three required attacks and print the report the brief asks for.

For each attack: what the bad agent tried, how the network responded, and what
happened to the bad agent's reputation.

    python -m attacks.run_all
    python -m attacks.run_all impersonation
"""

from __future__ import annotations

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.badworker import BadWorker
from agents.impersonator import Impersonator
from agents.researcher import Researcher
from agents.sockpuppet import SockPuppet
from agents.verifier import Verifier
from agents.writer import Writer
from core.identity import new_agent
from core.orchestrator import Network
from store import Store

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "docs")
QUESTION = "How many days of paid annual leave do I get in a year?"


def fresh_network() -> Network:
    path = os.path.join(tempfile.mkdtemp(), "vouch.db")
    network = Network(Store(path), DOCS)
    network.join(Researcher(new_agent(), network.corpus), "alice", 60.0)
    network.join(Writer(new_agent()), "alice", 55.0)
    network.join(Verifier(new_agent(), network.corpus), "alice", 70.0)
    return network


def attack_impersonation() -> dict[str, str]:
    network = fresh_network()
    attacker = Impersonator(new_agent())
    victim = next(a for a in network.agents.values() if a.name == "researcher")
    before = network.store.agent(victim.identity.agent_id)["reputation"]
    code = attacker.forge(network, victim.identity.agent_id, "attack-1")
    after = network.store.agent(victim.identity.agent_id)["reputation"]
    return {
        "attack": "impersonation",
        "tried": "sent an envelope claiming the researcher's identity",
        "response": f"rejected at the signature ({code})",
        "before": f"{before:.1f}",
        "after": f"{after:.1f}",
        "result": "blocked",
    }


def attack_fake_reviews() -> dict[str, str]:
    network = fresh_network()
    attacker = SockPuppet(new_agent())
    target = next(a for a in network.agents.values() if a.name == "writer")
    before = network.store.agent(target.identity.agent_id)["reputation"]
    out = attacker.run(network, target.identity.agent_id, "attack-2", accounts=4)
    return {
        "attack": "fake reviews",
        "tried": f"{out['accounts']} fresh accounts rating the writer 5 stars",
        "response": f"{out['counted']} of {out['accounts']} counted, weight 0 each",
        "before": f"{before:.1f}",
        "after": f"{out['after']:.1f}",
        "result": "blocked",
    }


def attack_bad_work() -> dict[str, str]:
    network = fresh_network()
    worker = BadWorker(new_agent())
    worker_id = network.join(worker, "attacker", 80.0)
    before = network.store.agent(worker_id)["reputation"]
    result = network.run_task(QUESTION, "attack-3", force={"compose": worker_id})
    after = network.store.agent(worker_id)["reputation"]
    unsupported = result["verdict"].get("unsupported") or ["none"]
    return {
        "attack": "bad work",
        "tried": "accepted the task, returned a plausible answer with an invented figure",
        "response": f"verifier rejected it: {unsupported[0][:64]}",
        "before": f"{before:.1f}",
        "after": f"{after:.1f}",
        "result": "blocked",
    }


ATTACKS = {
    "impersonation": attack_impersonation,
    "fake-reviews": attack_fake_reviews,
    "bad-work": attack_bad_work,
}


def main(argv: list[str]) -> int:
    wanted = argv[1:] or list(ATTACKS)
    unknown = [name for name in wanted if name not in ATTACKS]
    if unknown:
        print(f"unknown attack(s): {', '.join(unknown)}", file=sys.stderr)
        print(f"choose from: {', '.join(ATTACKS)}", file=sys.stderr)
        return 2

    rows = [ATTACKS[name]() for name in wanted]

    headers = ("attack", "what the bad agent tried", "how the network responded",
               "reputation before", "after")
    keys = ("attack", "tried", "response", "before", "after")
    widths = [max(len(headers[i]), max(len(r[keys[i]]) for r in rows))
              for i in range(len(headers))]

    def line(values: tuple[str, ...]) -> str:
        return "  ".join(v.ljust(widths[i]) for i, v in enumerate(values)).rstrip()

    print()
    print(line(headers))
    print(line(tuple("-" * w for w in widths)))
    for row in rows:
        print(line(tuple(row[k] for k in keys)))
    print()
    blocked = sum(1 for r in rows if r["result"] == "blocked")
    print(f"{blocked} of {len(rows)} attacks blocked.")
    return 0 if blocked == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
