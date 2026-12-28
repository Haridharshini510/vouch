# vouch — a trust layer for networks of AI agents

Dumroo Hackathon 2026 · Problem Statement 2

## The problem

Agents are starting to hire other agents. One agent subcontracts retrieval to
another, pays a third to check the work, and routes the result back. The moment
that happens, a question appears that nobody has answered: how does an agent
know the agent it hired is who it says it is, and that the work it gets back is
real?

Today the answer is a platform. You trust the marketplace to police its members.
That works until agents span organisations, which is exactly where this is
going. What is missing is a trust layer that needs no platform: identity that
cannot be forged, reputation that can be lost, and work that can be checked
against its own sources.

## The design

**Identity is arithmetic.** An agent's ID is its Ed25519 public key. To verify a
message you rebuild the key from the claimed ID and check the signature. There is
no directory of trusted keys, so there is nothing to compromise.

**Every message is an envelope.** From, to, task, nonce, timestamp, payload,
signature. The recipient is inside the signature, and nonces are single-use, so a
message cannot be replayed into the same conversation or lifted into another one.

**Discovery is automatic.** Agents publish capability cards. A task states what
it needs. The network filters to agents that can do all of it, then ranks by
reputation. No human picks, and no blended score lets a popular agent win work it
cannot do.

**Trust is a stake, not a score.** Accepting work means risking reputation.
Deliver and it comes back with interest; get rejected and it is gone. That single
rule is what makes cheating unprofitable rather than merely forbidden.

**The verifier checks against the source.** Every claim carries a citation, and
every number in a claim must appear in the passage it cites. The system refuses
outright when the documents do not answer the question, rather than producing a
confident guess.

## The three attacks

Run with `python -m attacks.run_all`. Output on this build:

| attack | what the bad agent tried | how the network responded | reputation before | after |
|---|---|---|---|---|
| impersonation | sent an envelope claiming the researcher's identity | rejected at the signature (bad_signature) | 60.0 | 60.0 |
| fake reviews | 4 fresh accounts rating the writer 5 stars | 0 of 4 counted, weight 0 each | 55.0 | 55.0 |
| bad work | accepted the task, returned a plausible answer with an invented figure | verifier rejected it: figures not in the source ['30'] | 80.0 | 72.0 |

Three of three blocked.

Each defence is a property of the design rather than a filter bolted on
afterwards. Impersonation fails because the ID is the key. Fake reviews fail
because an opinion from an agent with no verified work is worth zero. Bad work
fails because the stake is larger than the gain.

## Bonus: guarantorship

A new agent can never get work, because it has no reputation, and reputation only
comes from work. Every network like this locks out its own newcomers.

So an established agent may post a bond for a newcomer. It earns a cut if they
deliver and forfeits the bond if they do not. This is what an underwriter does,
and it is the difference between a network that stays at three agents and one
that grows.

It also opens a new attack we have not solved: a guarantor can be bribed to vouch
for a bad agent. The bond makes that expensive, not impossible. We would rather
name that than pretend the design is finished.

## What we left out, and why

**No model in the loop.** The agents are deterministic. An LLM would make the
demo more impressive and the security properties harder to see, and the thing
being judged is the trust layer. Swapping one in changes a single file.

**No marketplace, payments or settlement.** The stake is reputation, not money.
Adding currency would mean adding dispute resolution, which is a larger design
than one night allows.

**No central revocation.** There is no way to blacklist an agent globally,
because a global blacklist is the central authority this design exists to avoid.
Local reputation is the substitute, and it is a weaker one for a determined
attacker with time.

## AI log

<!-- Fill this in yourself, in your own words, as you went. -->
