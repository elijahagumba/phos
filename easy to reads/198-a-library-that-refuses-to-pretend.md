# 198. A library that refuses to pretend

*GOD: a research institution on disk, and the one thing it found that it would not claim. ADR 0474, ADR 0475.*

PHOS keeps re-reading the same books.

Every few weeks a session starts cold, decides Atlas's remaining questions are not all inside
industrial security, and goes looking for what control theory, information theory, thermodynamics
and history have each worked out about inferring a hidden state from too few measurements. It finds
something, writes a paragraph, and the next session starts cold again. The reading is not the work.
Finding it again is.

So the repository now carries a library. Not a folder of PDFs beside a prompt — a corpus in SQLite
with **2,614 sources**, 7,369 passages, 22,522 compiled claims, 4,148 concepts and 141,161 citation
edges, across eighteen fields from Computer Science to Arts and Humanities. Those numbers are what
`uv run python scripts/god.py stats` prints. They will be different tomorrow, and the command is the
only place they are true.

## What it is

`/god` in Cursor or Claude Code. It reads the library before it says anything.

It can search by meaning as well as by word, so "can we tell what is happening inside a plant we
cannot see into" finds a paper that says "hidden modes no output can reveal" — which a keyword
search cannot do. It returns the passage, the page and a passage id, so a claim can be checked
against the sentence it came from rather than against a summary.

It compiles a **dossier**: what the corpus says about a question, which disciplines answered, which
claims conflict, and — the part that matters — **what the corpus cannot say**. A gap is printed as a
gap. It is not left for the reader to notice by its absence.

## The one thing it found, and the one thing it refused

The question was whether a mechanism exists, outside control theory, that bounds what an observer
can know — and whether Atlas could use it.

**It refused the obvious answer.** The observability-matrix rank is the natural candidate and the
library has it. But every source holding it is Engineering or Computer Science. A cross-disciplinary
bridge needs two disciplines, and there is only one. So the bridge is recorded as refused, with the
condition that would reopen it: *an expedition acquiring observability scholarship from a field
outside control and computer science*. A system that had reported a discovery here would have been
lying, and this one is built so that it cannot.

**It found a real one, from two literatures that do not cite each other.** A 2014 information-theory
paper on the rate-information trade-off for Gaussian vector channels, and a 2025 statistical-physics
paper bounding entropy production below by a divergence and a relaxation timescale. Both state a
bound that no arrangement of the system escapes. The connection is stored with its evidence — both
passages, both source ids — and with the difference between the domains written down beside it: one
constrains a communication channel, the other constrains thermal relaxation, so a result about one
is not a result about the other.

From that, a candidate architecture: a page that reports, per subsystem, how far an observation sits
from a **physically derived** bound rather than a threshold tuned per corpus. It is stored as
`proposed`. It is not implemented. It is not measured. And it carries the thing that makes it a
claim rather than a preference:

> the bound-derived margin must separate labelled deviations from benign observations by a wider
> margin than a tuned threshold on the same features, **and must lose that advantage when the bound
> term is replaced by a shuffled bound.**

## What it will not do

It will not acquire a paper it has no licence to keep. Thirty-nine sources in the corpus came back
`restricted` and are not retried. An unnamed host is refused rather than asked at a guessed rate.
Most of those thirty-nine are publishers whose platforms license text-mining per agreement, and an
open-access flag on an index is not that agreement.

It will not call an abstract a paper. Sixty sources hold full text; 2,181 hold an abstract and say
so, on the record, in every place they are retrieved.

It will not surface a confidence as a probability. The finding above sits at 0.25, which is GOD's
judgement and is labelled as exactly that wherever it appears.

It will not touch Atlas. The offline core is still offline: no detector imports the library, the
library imports no detector, and both directions are now tested from the source rather than trusted.
A candidate becomes an experiment through a declaration ADR and the GENESIS gate, or it stays a
candidate.

## The sentence worth keeping

An institution is not a knowledge base. A knowledge base tells you what it has. This one tells you
what it has, **what it does not have**, and **what it already refused to conclude** — and it tells
the next session, on disk, before that session has asked.

Version 1 still stands at eight of twelve. Nothing here was measured on a plant, and nothing here
moved a frozen number.

---

*Next: [199](199-README.md) is not written yet. The library grows with `scripts/god.py expedition`;
the demonstration is `docs/god/retrieval-notes.md`.*
