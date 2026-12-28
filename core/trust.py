"""Reputation you can lose, and the stake that makes losing it expensive.

The rule the whole design rests on: an agent must put reputation at risk to
accept work. Deliver and you get it back with interest. Get rejected by the
verifier and it is gone.

That single rule is what makes the three attacks unprofitable rather than
merely forbidden. Impersonation fails earlier, at the signature. Fake reviews
are worth nothing because a review only counts if the reviewer has verified
work of its own. And bad work costs more stake than it could ever earn back.
"""

from __future__ import annotations

from store import Store

START_REPUTATION = 50.0
STAKE_FRACTION = 0.10
MIN_STAKE = 1.0
SUCCESS_GAIN_FRACTION = 0.20
GUARANTOR_BOND = 10.0
GUARANTOR_CUT = 2.0
REVIEWS_NEEDED_FOR_FULL_WEIGHT = 5


def stake_for(reputation: float) -> float:
    """What an agent must risk to accept one task."""
    return round(max(MIN_STAKE, reputation * STAKE_FRACTION), 2)


def accept(store: Store, agent_id: str, task_id: str) -> float:
    row = store.agent(agent_id)
    if row is None:
        raise KeyError(agent_id)
    stake = stake_for(row["reputation"])
    store.audit(
        "stake_locked",
        from_id=agent_id,
        task_id=task_id,
        detail=f"{stake} reputation at risk",
    )
    return stake


def settle_success(store: Store, agent_id: str, task_id: str, stake: float) -> float:
    row = store.agent(agent_id)
    gain = round(stake * SUCCESS_GAIN_FRACTION, 2)
    new = round(row["reputation"] + gain, 2)
    store.set_reputation(agent_id, new)
    store.ledger_entry(agent_id, gain, "task_verified")
    store.audit(
        "stake_released",
        from_id=agent_id,
        task_id=task_id,
        detail=f"+{gain} reputation, now {new}",
    )
    _pay_guarantor(store, agent_id, success=True)
    return new


def settle_failure(
    store: Store, agent_id: str, task_id: str, stake: float, reason: str
) -> float:
    row = store.agent(agent_id)
    new = round(row["reputation"] - stake, 2)
    store.set_reputation(agent_id, new)
    store.ledger_entry(agent_id, -stake, "task_slashed")
    store.audit(
        "stake_slashed",
        from_id=agent_id,
        task_id=task_id,
        detail=f"-{stake} reputation, now {new}. {reason}",
    )
    _pay_guarantor(store, agent_id, success=False)
    return new


def review_weight(store: Store, reviewer_id: str) -> tuple[float, str]:
    """How much this reviewer's opinion is worth, and why.

    Zero until the reviewer has verified work of its own. That is the whole
    defence against a ring of fresh accounts upvoting each other: a sock
    puppet has no history, so its opinion carries no weight at all.
    """
    done = store.verified_work_count(reviewer_id)
    if done == 0:
        return 0.0, "reviewer has no verified work, weight 0"
    weight = round(min(1.0, done / REVIEWS_NEEDED_FOR_FULL_WEIGHT), 2)
    return weight, f"reviewer has {done} verified task(s), weight {weight}"


def record_review(
    store: Store,
    reviewer_id: str,
    subject_id: str,
    task_id: str,
    rating: float,
) -> tuple[bool, float, str]:
    """Store a review, count it only if the reviewer has earned standing."""
    weight, reason = review_weight(store, reviewer_id)
    counted = weight > 0
    store.add_review(reviewer_id, subject_id, task_id, rating, weight, counted, reason)
    store.audit(
        "review_recorded" if counted else "review_ignored",
        from_id=reviewer_id,
        to_id=subject_id,
        task_id=task_id,
        detail=f"rating {rating} {reason}",
    )
    if counted:
        row = store.agent(subject_id)
        if row is not None:
            delta = round(weight * (rating - 3.0), 2)
            store.set_reputation(subject_id, round(row["reputation"] + delta, 2))
            store.ledger_entry(subject_id, delta, "review")
    return counted, weight, reason


# ---------------- guarantorship (the bonus) ----------------
#
# A new agent can never get work, because it has no reputation, and reputation
# only comes from work. So an established agent may post a bond for it. This is
# what an underwriter does, and it is the only way a network like this grows
# past its first few members.


def guarantee(store: Store, guarantor_id: str, newcomer_id: str) -> float:
    guarantor = store.agent(guarantor_id)
    newcomer = store.agent(newcomer_id)
    if guarantor is None or newcomer is None:
        raise KeyError("unknown agent")
    if newcomer["guaranteed_by"] is not None:
        raise ValueError(f"{newcomer['name']} is already guaranteed")
    if guarantor["reputation"] < GUARANTOR_BOND * 2:
        raise ValueError("guarantor reputation too low to post a bond")

    store.set_reputation(
        guarantor_id, round(guarantor["reputation"] - GUARANTOR_BOND, 2)
    )
    store.ledger_entry(guarantor_id, -GUARANTOR_BOND, "bond_posted")
    store.set_bond(newcomer_id, GUARANTOR_BOND, guarantor_id)
    store.audit(
        "bond_posted",
        from_id=guarantor_id,
        to_id=newcomer_id,
        detail=f"{guarantor['name']} staked {GUARANTOR_BOND} on {newcomer['name']}",
    )
    return GUARANTOR_BOND


def _pay_guarantor(store: Store, agent_id: str, *, success: bool) -> None:
    row = store.agent(agent_id)
    if row is None or row["guaranteed_by"] is None:
        return
    guarantor_id = row["guaranteed_by"]
    guarantor = store.agent(guarantor_id)
    if guarantor is None:
        return

    if success:
        new = round(guarantor["reputation"] + GUARANTOR_CUT, 2)
        store.set_reputation(guarantor_id, new)
        store.ledger_entry(guarantor_id, GUARANTOR_CUT, "guarantee_cut")
        store.audit(
            "guarantee_paid",
            from_id=guarantor_id,
            to_id=agent_id,
            detail=f"+{GUARANTOR_CUT}, now {new}",
        )
    else:
        bond = row["bond"]
        new = round(guarantor["reputation"] - bond, 2)
        store.set_reputation(guarantor_id, new)
        store.ledger_entry(guarantor_id, -bond, "bond_forfeited")
        store.set_bond(agent_id, 0.0, guarantor_id)
        store.audit(
            "bond_forfeited",
            from_id=guarantor_id,
            to_id=agent_id,
            detail=f"-{bond} forfeited, guarantor now {new}",
        )
