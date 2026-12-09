# 199. The one representation the data permits

*Twelve ways to see a plant, and the measurement of how many this plant allows. ADR 0478, ADR 0479, ADR 0480.*

The programme asked for an architecture that would make Atlas fundamentally more capable. It did
not ask for a better residual detector; it asked what Atlas could become if we stopped assuming we
already knew how to build it. So the first honest question was not "what should we build" but
**"what can this data even see."**

## Twelve frames

A frame is a way of representing an industrial process. Nine are written down as a table, each with
four things that cannot be skipped: what it studies, what it computes, what information it needs,
and **what it structurally cannot express**. A frame with no stated blindness is refused by a test,
because a representation that cannot say what it misses is a slogan.

- The **residual** — a gap from a fitted model of normal. Its blindness: it cannot tell an unusual
  departure from an impossible one. It has no physics, so a physically impossible reading that
  happened to be in the training set is normal to it.
- The **declared law** — a property checked as events arrive. Its blindness: it can only report what
  somebody wrote down, and it offers no way to discover the specification is incomplete.
- The **constraint system** — which *set of relations* is inconsistent. A diagnosis, not a
  magnitude.
- **Analytical redundancy** — two independent estimates of one quantity, so the residual survives
  with no model of normal at all.
- **Set membership**, **hybrid automaton**, **relational graph**, **information bound**,
  **trajectory**, **causal diagram**, **energy balance**, and one that did not come from engineering
  at all: **an institutional reporting hierarchy**, which studies who reports what to whom and what a
  lying subordinate could hide.

## The measurement

Take the information a corpus actually carries and ask which frames can run.

On HAI — the only real corpus PHOS has — there is continuous telemetry, timestamps, and a labelled
normal slice. It has no work-order column, no operator identity, no mode register, no declared
topology, and no units.

**Exactly one of the twelve frames can run.**

On a plant that declares its topology, its units, its discrete events and its command/feedback
pairs, **eight** can.

That single number explains six refusals the repository had recorded separately and had been reading
as six problems. Why can the operator queue not be ranked? Because ranking needs a frame that
produces a cause, and the only available frame produces a distance. Why is the false-positive load
the model's own behaviour rather than evidence about the plant? Because a frame with no physics can
only measure its own surprise. Why can no aggregation reach the alert budget? Because a magnitude
per feature, capped, cannot express a conflict set.

They are one finding seen six times.

## What happened to the best idea

The most promising candidate in the repository was a page that reports how far an observation sits
from a *physically derived* bound rather than a tuned threshold. It had a real mechanism, real
sources, and a falsification test that could fail.

The critic defeated it. Not with an opinion — with a check. The frame it needs requires **declared
topology** and **unit context**, and the corpus carries neither. A candidate that needs information
the plant does not have is not a candidate for this plant.

It is recorded as refused, with the condition that would reopen it.

## And one piece of arithmetic

The same session added a dimensional check, because the programme was one bad analogy away from
building on a transfer that does not hold:

```
J/bit == bit/s   →  inconsistent
```

Energy per unit of information is not information per unit of time. `W == J/s` is consistent. A
transfer that fails this is not a mechanism, and finding out costs milliseconds rather than an
experiment.

## What this is not

It is not a new detector. Nothing was measured on a plant. Version 1 still stands at eight of twelve,
and no frozen number moved.

It is also not a claim that the eighth frame would work. It is a narrower claim, and a checkable
one: **the number of representations an information set permits is computable, and this plant's set
permits one.**

## The ask that falls out of it

If one change could move detection, attribution, evidence quality and false-positive control
together, it is not a model. It is three pieces of information a plant already has and has not given
us: **declared topology, engineering units, and discrete events.**

That is a smaller request than "give us your plant", and it is the difference between one frame and
eight. It is the conversation, and it is the only thing standing between this research and an
experiment worth declaring.

---

*Next: [200](200-README.md) is not written yet. The reasoning is `docs/god/mega-session-2026-11-30.md`;
the corpus arithmetic is `docs/god/corpus-status.md`.*
