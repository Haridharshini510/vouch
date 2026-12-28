AI log
What I used AI for, what it got wrong, and what I changed or rejected. Written
as it happened, 27 to 28 December 2026.

21:30 — picking a problem statement
Asked: given three problem statements and a 24 hour window, which one plays to
what I have actually built.

Got back: PS2, the agent network, because it needs no external dataset and
because the trust question is the same one my retrieval project answers when it
refuses to answer.

Was it right? Yes. The other two would have spent most of the window on data
plumbing.

What I changed: I did not accept the first version of the advice, which was to
pick whichever statement was closest to education. There was no education
statement. It had guessed before reading the list, and said so when the list
arrived.

22:15 — the design
Asked: how to make three agents that do not trust each other actually safe.

Got back: identity as a public key, every message signed, and reputation that
an agent has to stake before it can accept work. The stake was the idea that
made the other three defences fall out of one rule.

Was it right? The stake is the part I would defend. The first draft had
reputation as a score that only went up, which does not stop anything.

What I rejected: an agent framework. It would have hidden the message passing,
which is the exact thing being judged here, and added a dependency a judge has
to install.


00:40 — the three attacks
Asked: build one attacker per required attack, plus a runner that prints what
the bad agent tried, how the network responded, and what happened to its
reputation.

Got back: three attacker modules and one command.

Was it right? Mostly. The fake reviews attack worked, but its endpoint reported
the wrong field, which I only found later.

What I would log against myself
The build is deliberately small and the answering part is a toy corpus. I chose
that, and the brief asks for it, but it means the demo shows a system that
survives attacks rather than one that does a lot. The guarantor bribe is still
open and the write-up says so rather than hiding it.