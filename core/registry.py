"""Capability cards and automatic discovery.

An agent advertises what it can do. A task states what it needs. Discovery
picks the agent, with no human in the loop: first filter to agents that can
actually do every required thing, then rank what is left by reputation.

The filter-then-rank order is deliberate. Ranking on a blended score lets a
very well regarded agent win a job it cannot do, which is the failure mode you
see in every recommendation system that mixes fit and popularity into one
number.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Iterable

from store import Store


@dataclass
class Candidate:
    agent_id: str
    name: str
    reputation: float
    capabilities: list[str]
    eligible: bool
    reason: str
    score: float = 0.0
    breakdown: dict[str, Any] = field(default_factory=dict)


def register(
    store: Store,
    agent_id: str,
    name: str,
    owner: str,
    capabilities: Iterable[str],
    allowed_actions: Iterable[str],
    reputation: float = 50.0,
    guaranteed_by: str | None = None,
) -> None:
    store.add_agent(
        agent_id, name, owner, capabilities, allowed_actions, reputation, guaranteed_by
    )
    store.audit(
        "agent_registered",
        from_id=agent_id,
        detail=f"{name} can {', '.join(sorted(capabilities))}",
    )


def card(store: Store, agent_id: str) -> dict[str, Any] | None:
    row = store.agent(agent_id)
    if row is None:
        return None
    return {
        "agent_id": row["agent_id"],
        "name": row["name"],
        "owner": row["owner"],
        "capabilities": json.loads(row["capabilities"]),
        "allowed_actions": json.loads(row["allowed_actions"]),
        "reputation": round(row["reputation"], 2),
        "guaranteed_by": row["guaranteed_by"],
    }


def discover(
    store: Store,
    required: Iterable[str],
    *,
    exclude: Iterable[str] = (),
    min_reputation: float = 0.0,
) -> list[Candidate]:
    """Every registered agent, ranked. Ineligible ones carry the reason."""
    required_set = set(required)
    excluded = set(exclude)
    candidates: list[Candidate] = []

    for row in store.agents():
        agent_id = row["agent_id"]
        caps = set(json.loads(row["capabilities"]))
        missing = required_set - caps

        if agent_id in excluded:
            reason = "excluded by caller"
        elif missing:
            reason = f"missing {', '.join(sorted(missing))}"
        elif row["reputation"] < min_reputation:
            reason = f"reputation {row['reputation']:.1f} below floor"
        else:
            reason = "eligible"

        candidates.append(
            Candidate(
                agent_id=agent_id,
                name=row["name"],
                reputation=row["reputation"],
                capabilities=sorted(caps),
                eligible=reason == "eligible",
                reason=reason,
            )
        )

    eligible = [c for c in candidates if c.eligible]
    eligible.sort(key=lambda c: (-c.reputation, c.name))
    for index, candidate in enumerate(eligible, start=1):
        candidate.score = round(candidate.reputation - index * 0.001, 3)
        candidate.breakdown = {
            "covered": sorted(required_set),
            "rank": index,
            "reputation": round(candidate.reputation, 2),
        }
    return candidates


def select(store: Store, required: Iterable[str], **kwargs: Any) -> Candidate | None:
    """The winner, or None. Discovery is automatic: no human chooses."""
    for candidate in discover(store, required, **kwargs):
        if candidate.eligible:
            store.audit(
                "agent_selected",
                from_id=candidate.agent_id,
                detail=f"{candidate.name} chosen for {', '.join(sorted(set(required)))}"
                f" at reputation {candidate.reputation:.1f}",
            )
            return candidate
    store.audit("selection_failed", detail="no eligible agent")
    return None
