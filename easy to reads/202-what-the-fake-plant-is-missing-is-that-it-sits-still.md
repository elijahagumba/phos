# 202 — The thing our fake plant is missing isn't noise. It's that it only ever sits still

**Everything here comes from the simulator or from published research. Nothing here is a detection
rate, and nothing here is evidence about a real plant.**

This note is about a research question we asked six times over, in six different fields, and got the
same answer back from four of them.

## The question

We know our simulated plants are rough. We wrote that down. The obvious instinct is to make them
smoother — better equations, more detail, finer physics — until they look like the real thing.

That instinct is wrong, and it is wrong in a specific and interesting way.

## What we did

The research library in this repository has 15,263 sources in it. It could not answer the question at
all: the best match for "industrial plant simulation fidelity" scored **0.032** and every hit was about
something else. So we went out to the literature directly, in six directions at once — industrial
process engineering, the formal standards for validating models, system identification, ICS security
testbeds, generative machine learning, and how plants are actually operated by people.

Those six did not compare notes. Four of them independently said the same thing.

## What four of them said

**A real plant is not one machine behaving one way. It is several machines, each behaving differently,
switching between them.**

The formal name for this is a hybrid automaton, and its whole point is that *each mode has its own
equations*. Not one set of equations with a wider tolerance. A different set.

And the numbers are not small. A refinery crude unit runs two base modes plus about **fifteen more**
run-modes, distinguished by which cuts it is taking and what crude it is eating. Two hydrotreaters at
the same refinery have **ten to fifteen** each. The standard Tennessee Eastman benchmark — the most
famous simulated plant in process control — has **seven**.

Switching between them is not instant. A refinery crude unit spends **three hours** in a transition
mode. A gas turbine power station takes **thirty-five to eighty minutes** to go from synchronising to
full load when it is warm, and **three to four hours** when it is cold.

## What our simulator does

It has one operating point. One number, `level_setpoint_fraction`, per loop. And when you look at what
the simulator hands to the detector — the sample record — there is no field for "which mode was the
plant in". Not "it defaults to one". There is no such field.

So our fake plant sits still. Permanently. It is a plant that has never had a Tuesday afternoon grade
change, never warmed up from cold, never been walked from one product to another over three hours.

## Why that is worse than it sounds

Our detector learns relationships between signals. *When the level rises, this flow follows, with this
lag, in this shape.* That is what it means by normal.

Now change the product grade. Every one of those relationships changes — legitimately, together, in a
coordinated way. That is exactly what a real plant does on a Tuesday, and exactly what an attack
trying to be subtle also looks like.

Our simulator can produce neither. It produces the steady state, forever, and then we hand the detector
an attack and ask whether it noticed. The detector has never been shown the single hardest thing real
plants do routinely.

We had already half-noticed this. There is careful reasoning in the code about how long a stretch of
normal history you need before fitting — long enough to cover "the slowest cycle a scenario's signals
actually have". That is the right instinct, applied to things that repeat. Modes are the things that
*don't* repeat, and they are simply absent.

## The good news, which is unusual

We do not have to invent the mode machine. **ISA-88** — the international standard for batch control,
also published as IEC 61512 — already defines the state alphabet and, crucially, which transitions are
legal. Idle, Running, Holding, Stopping, Complete. And one rule that a naive simulator would certainly
get wrong: **you cannot go from Running straight to Idle.** That is a free, non-invented constraint
that our engine currently has no way to express.

## What we are not doing

We are not building it yet. We have been here before, last time we touched this engine: we found that
three of the seven kinds of "ordinary trouble" it claimed to model had never been implemented at all.
The lesson was that adding mechanism without measuring it is how a fake plant quietly grows a
personality that isn't real.

So the mode machine is written down as a **proposal**, with a test that can kill it:

> Build two simulators of the same plant — the one we have, and one with modes. Calibrate both against
> the same real telemetry. Compare how well each predicts operating periods it was not fitted on. **If
> the one with modes is not materially better, this whole idea is wrong.**

That test needs real plant data. Which brings us to the thing this research actually turned up.

## The one number nobody has

We asked, across all six directions: **what fraction of the time is a real plant away from steady
state?**

It is not in the literature. Anywhere.

It matters more than it sounds. If a real plant is away from steady state a few percent of the time,
then a deviation is genuinely rare, and a detector that fires on them is doing something sensible. If
it is away from steady state **a third of the time**, then "normal" is mostly the transitions
themselves, and a detector built on a steady-state baseline is measuring the wrong thing — it will call
ordinary operation suspicious all day and be right about nothing.

We cannot work out which world we are in from public data, because answering it needs a plant's mode
timeline, and nobody publishes one.

So we have put it in the letter we would send a design partner, phrased so it takes one sentence to
answer: *"about a third of the time, mostly grade changes on Tuesdays."*

That is not us being unable to do the engineering. It is a fact that only exists inside a plant, and
asking for it honestly is a better use of a conversation than guessing at it and building the wrong
thing for a year.

## Also worth knowing

**We are not calling it a digital twin, and now we have a definition to point at.** A testbed is
generic; a digital twin is a replica of *one specific* plant, every component from the original. By
that definition we have three generic simulated plants. That is a respectable thing to be.

**We are not going to train a generative model to fake a plant.** The evidence against is unusually
one-sided. A control experiment built every per-signal distribution correctly and destroyed every
relationship between signals — and a standard similarity score rated it **0.995 out of 1.000**, i.e.
indistinguishable from real. The metric was blind to the thing that mattered entirely. And the
circularity is mechanical: a generator trained on normal plant data will produce data our detector finds
normal, by construction, so scoring the detector on it measures nothing but the generator.

**And we are not putting a single "realism score" on any of this.** Every serious framework refuses to
give one. NASA's model-credibility standard rolls its eight factors up by taking the **minimum**, not
the average — one weak factor sinks the whole claim. And the canonical paper on validation metrics says
a metric must **exclude any indication of whether the agreement is "good" or "excellent"**, by name.
A number that says "0.87 realistic" is not a measurement. It is an opinion wearing a decimal point.

## Where we actually stand

By NASA's own validation scale we are at **Level 1** of 4. Level 2 needs comparison against a
representative real system. Level 3 needs a representative real *environment*, with the plant's whole
operating domain covered. Level 4 needs the actual plant.

No amount of work inside this repository moves us past Level 1. That is not a failure of effort. It is
what the scale is for.

## The one sentence

We thought we needed a better fake plant. What we needed was a fake plant that *does something* — and
the most useful question we can ask a real operator is not "is your plant normal" but "how often is it
not".
