# 201 — Three things the simulator said happened, and didn't

**Every number on this page comes from a simulator.** The plant is a model, not a capture. Nothing
here is a detection rate, and nothing here may be quoted as evidence about a real plant.

This note is about a mistake in our own test equipment, found by measuring it instead of reading it.

## What the simulator claimed

The engine that generates synthetic plant data has an option for "realism". Turn it on and it says
your plant will have ordinary bad days: a transmitter drifting out of calibration, a filter slowly
fouling, a shift where a grade change moves several setpoints together, a startup after a shutdown,
an operator taking a loop to manual and putting it back.

Seven kinds of ordinary trouble. They exist because a detector that is only ever shown a perfectly
calm plant will call anything unusual an attack. To measure a false-positive rate you need a plant
that is genuinely messy, in the ways real plants are messy, without being under attack.

## What we measured

We ran the water works twice from the same seed. Once quiet. Once with each kind of trouble turned
on. Then we compared what the plant was actually doing — not what its instruments said, what the
process itself did.

| Trouble the engine said it added | Signals in the process that changed |
|---|---|
| A startup or shutdown | **0** |
| A grade change | **0** |
| An operator taking a loop to manual | **0** |
| A transmitter going wrong | 8 |
| A network dropout | 0 in the process, but 60 frames vanished from the capture |

Three of the seven did nothing at all. The code that draws them was written, the code that describes
them was written, and the code that applies them to the plant was never written. Nobody noticed
because the list was checked by counting what the planner *planned*, not what the plant *did*.

## Why that is worse than a missing feature

The engine writes a file beside every corpus saying what happened in it — ground truth, for a human
reading a diagnostic. So a run could ship a document reading "a grade change moved three setpoints
together at 14:32", next to telemetry identical to a plant where nothing happened. The record pointed
the wrong way.

And two of the twelve diagnostic scenarios the engine offers — startup-and-shutdown, and process
disturbances — were built entirely out of those three. Each one ran the plant quiet and announced a
benign cause. Three of twelve diagnostics were measuring nothing.

The benign class also counted these three as hard cases. It was advertising seven kinds of ordinary
trouble and had four.

## What we changed

The engine now keeps one list of the kinds it can actually produce: transmitter faults, slow fouling,
seasonal drift, network dropouts. Asking for anything else is **refused** when you configure the run,
with a message naming every kind you asked for that does not exist yet. The two diagnostics that had
no cause now refuse as well, rather than running.

Refusing is the point. A refusal is a result. The alternative — keep generating, and write a note
saying the numbers are a bit off — is how a measurement quietly stops meaning anything.

We did not implement the three missing kinds in this change. Each needs real physics: a startup is a
whole plant moving through a region it does not normally visit, a grade change is several loops
moving together and settling, an operator intervention is a loop changing mode. Inventing three more
guesses would repeat exactly the mistake this note is about.

## What this costs us

**The honest benign class is smaller than the one we described.** Every false-positive figure we have
ever measured against this engine was measured against a class that was 57% empty. Those figures were
not wrong about the corpus in front of them. They were wrong about how much of real plant life that
corpus contained.

That is uncomfortable and it is the correct direction. A simulator that overstates its own messiness
is worse than one that admits it is tidy, because the first one makes a detector look calmer than it
will be.

## Three more things this reading found

Written down here because we are not going to fix them in the same breath:

1. **The historian is cleaner than the instruments.** The wire carries a 16-bit count, like a real
   transmitter. The telemetry file carries five decimal places. A real historian's export *is* the
   count scaled back, so our detector is learning detail no real plant could give it.
2. **Three of the five plant families cannot be reached.** They are built and registered, but the
   entry point only knows three hand-written plants, so every diagnostic sees the same three.
3. **There is no dead time anywhere.** Nothing in the plant physics has a transport delay. Dead time
   is the single hardest thing about controlling a real process — it is why loops oscillate and why
   tuning is hard — and our plants do not have any.

Each of those needs its own declaration before it is built. None of them is a number we can quote
about a real plant.

## The one sentence

We thought our fake plant had seven kinds of ordinary bad day. It had four, and the file it wrote
about itself said otherwise. Counting what the plant does, rather than what the planner intended, is
the only way that gets caught.
