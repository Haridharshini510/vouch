"""Runs one task end to end across the network.

Discovery picks the agents, every hop is a signed envelope, the verifier
decides whether the work was good, and the trust layer settles the stake.
Nothing here trusts a caller: agents only ever see payloads that survived
`open_envelope`, so a forged message never reaches them at all.
"""

from __future__ import annotations

import uuid
from typing import Any

from agents.researcher import load_corpus
from core import registry, trust
from core.bus import EnvelopeRejected, NonceCache, open_envelope, seal
from core.identity import new_agent
from store import Store


class KillSwitchEngaged(RuntimeError):
    pass


class _Requester:
    """The network's own identity, the party that asks for work."""

    def __init__(self) -> None:
        self.identity = new_agent()
        self.name = "requester"


class Network:
    def __init__(self, store: Store, docs_dir: str = "data/docs") -> None:
        self.store = store
        self.corpus = load_corpus(docs_dir)
        self.nonces = NonceCache()
        self.agents: dict[str, Any] = {}
        self.killed = False
        self.requester = _Requester()

    def join(self, agent: Any, owner: str,
             reputation: float = trust.START_REPUTATION,
             guaranteed_by: str | None = None) -> str:
        agent_id = agent.identity.agent_id
        self.agents[agent_id] = agent
        registry.register(self.store, agent_id, agent.name, owner,
                          agent.capabilities, agent.allowed_actions,
                          reputation, guaranteed_by)
        return agent_id

    def kill(self) -> None:
        self.killed = True
        self.store.audit("kill_switch", detail="operator halted the network")

    def deliver(self, sender: Any, to_id: str, task_id: str,
                payload: dict[str, Any]) -> dict[str, Any]:
        """Sign, send, verify on receipt. Raises EnvelopeRejected."""
        envelope = seal(sender.identity, to_id, task_id, payload)
        try:
            opened = open_envelope(envelope, self.nonces, expected_to=to_id)
        except EnvelopeRejected as rejected:
            self.store.audit("envelope_rejected", from_id=envelope.get("from_id"),
                             to_id=to_id, task_id=task_id,
                             code=rejected.code, detail=rejected.detail)
            raise
        self.store.audit("envelope_accepted", from_id=envelope["from_id"],
                         to_id=to_id, task_id=task_id,
                         detail=f"{self._name(envelope['from_id'])} to {self._name(to_id)}")
        return opened

    def _name(self, agent_id: str) -> str:
        if agent_id == self.requester.identity.agent_id:
            return "requester"
        agent = self.agents.get(agent_id)
        return getattr(agent, "name", agent_id[:8])

    def _pick(self, required: list[str], force: dict[str, str] | None) -> Any:
        forced = (force or {}).get(required[0])
        if forced:
            self.store.audit("agent_forced", from_id=forced,
                             detail=f"caller pinned {required[0]}")
            return self.agents[forced]
        candidate = registry.select(self.store, required)
        return None if candidate is None else self.agents[candidate.agent_id]

    def run_task(self, question: str, task_id: str | None = None,
                 force: dict[str, str] | None = None) -> dict[str, Any]:
        if self.killed:
            raise KillSwitchEngaged("network halted by operator")

        task_id = task_id or f"task-{uuid.uuid4().hex[:8]}"
        self.store.add_task(task_id, question, ["retrieve", "compose", "verify"])
        self.store.audit("task_opened", task_id=task_id, detail=question)

        researcher = self._pick(["retrieve"], force)
        writer = self._pick(["compose"], force)
        verifier = self._pick(["verify"], force)
        if not (researcher and writer and verifier):
            self.store.set_task_status(task_id, "failed",
                                       {"reason": "no eligible agents"})
            return {"task_id": task_id, "status": "failed",
                    "reason": "no eligible agents"}

        r_stake = trust.accept(self.store, researcher.identity.agent_id, task_id)
        found = researcher.handle(self.deliver(self.requester,
                                               researcher.identity.agent_id,
                                               task_id, {"question": question}))

        w_stake = trust.accept(self.store, writer.identity.agent_id, task_id)
        drafted = writer.handle(self.deliver(researcher, writer.identity.agent_id,
                                             task_id,
                                             {"question": question, **found}))

        verdict = verifier.handle(self.deliver(writer, verifier.identity.agent_id,
                                               task_id,
                                               {"claims": drafted.get("claims", []),
                                                "refused": drafted.get("refused", False)}))

        accepted = verdict["verdict"] in ("accepted", "refused")
        trust.settle_success(self.store, researcher.identity.agent_id, task_id, r_stake)
        if accepted:
            trust.settle_success(self.store, writer.identity.agent_id, task_id, w_stake)
        else:
            reason = "; ".join(verdict.get("unsupported", []))[:200] or "rejected"
            trust.settle_failure(self.store, writer.identity.agent_id, task_id,
                                 w_stake, reason)

        result = {"task_id": task_id, "question": question,
                  "status": "accepted" if accepted else "rejected",
                  "verdict": verdict, "answer": drafted.get("answer", ""),
                  "agents": {"researcher": researcher.name,
                             "writer": writer.name,
                             "verifier": verifier.name},
                  "passages": len(found.get("passages", []))}
        self.store.set_task_status(task_id, result["status"], result)
        self.store.audit("task_settled", task_id=task_id,
                         detail=f"{result['status']} by {writer.name}")
        return result
