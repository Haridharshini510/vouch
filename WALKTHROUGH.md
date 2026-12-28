# What you need to know before the live call

Fifteen minutes, code open, they ask you to explain it and change something small.
This is the short version. Read it twice.

## The one sentence

> Cheating has to cost more than it earns, so every agent stakes reputation to
> accept work and loses it if the verifier rejects the work.

Everything else is machinery around that sentence.

## The four questions they will ask

**"How does an agent prove who it is?"**
Its ID is its public key. To verify a message I rebuild the public key from the
claimed ID and check the signature against it. There is no registry of keys, so
there is nothing to tamper with. File: `core/identity.py`, function `verify`.

**"What stops a replayed message?"**
Every message carries a single-use nonce and a timestamp inside the signed part.
The nonce cache rejects a second use, and anything older than two minutes is
refused. File: `core/bus.py`, `NonceCache` and `open_envelope`.

**"Why does a fake review do nothing?"**
A review's weight is zero until the reviewer has verified work of its own. Four
fresh accounts have no history, so all four carry zero weight. File:
`core/trust.py`, `review_weight`.

**"How do you know the answer is right?"**
Every claim carries a citation, and the verifier checks that the cited passage
exists and that every number in the claim appears in it. If the documents do not
answer the question, the network refuses instead of guessing. Files:
`agents/verifier.py`, `agents/writer.py`.

## The change they might ask for

Likely candidates, and where to go:

- Change the stake size: `STAKE_FRACTION` in `core/trust.py`.
- Make reviews need more history: `REVIEWS_NEEDED_FOR_FULL_WEIGHT` in the same file.
- Tighten the freshness window: `MAX_SKEW_SECONDS` in `core/bus.py`.
- Add a fourth attack: copy `agents/badworker.py`, add it to `ATTACKS` in
  `attacks/run_all.py`.

Say the file and the constant out loud before you type. They are checking that
you know where things live, not that you can type fast.

## What to say if they push on limits

Do not defend what is not there. Say: no central revocation, a guarantor can
still be bribed, and the stake is reputation rather than money so a determined
attacker with many identities and patience can outlast it. Then say what you
would build next, which is a cost to create an identity.

Owning the limits reads as more senior than pretending there are none.

## Numbers to have ready

- 19 tests, 6 of them security properties
- 3 attacks, 3 blocked
- 5 documents, 3 sample questions, 1 of them unanswerable on purpose
- zero API keys required
