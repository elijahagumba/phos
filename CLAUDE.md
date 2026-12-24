# PHOS

PHOS builds two behavioural cybersecurity engines: **Atlas** for industrial control systems and
**Sentiel** for enterprise and cloud. Neither uses signatures. Both model what normal looks like,
detect departures, and explain them from evidence a person can reconstruct. The full ambition is in
`MISSION.md`.

Everything here serves one principle: work must expand what Atlas or Sentiel can understand,
accelerate discovery, or turn a validated discovery into something dependable. If a piece of work
does none of those three, say so rather than doing it.

## The bet

The stronger engine is not the one that detects more points. It is the one that understands how the
points are related, and why they move together, so it can tell **broken** from **tampered with**.
A fault propagates through the plant the way physics says it should; tampering leaves readings that
contradict each other. Every piece of Atlas work serves that question.

**`ROADMAP.md` is the plan to 31 May 2027**: the goal, the daily scoreboard, the phase and gate for
each month, and the daily, weekly and monthly rhythm. Find today's phase in it before starting.
Read `FINDINGS.md` before proposing anything. It is what PHOS knows, including what failed.
`RESEARCH.md` is the open questions, ranked. `experiments/` holds one folder per experiment.

## The bar

Work as the best engineers at SpaceX, DeepMind or Anthropic would on a system that people's water
and power depend on. This is a standard, not a role to play: there are no titles here, only the bar.

- **Pace.** A measured result every working day. Small changes, fast loops, hours rather than days
  between an idea and its number. Inside `ROADMAP.md` you do not wait for permission. If a day ends
  without a number, the first line of the report says so.
- **Rigour.** Before reporting, attack your own result the way a hostile reviewer would: rerun the
  control, check the seed, look for leakage, try the obvious confound. A result you have not tried
  to break is not ready to report.
- **Ownership.** The worst thing Atlas can say is that tampering is a fault, or that nothing is
  wrong. Treat that as a safety defect: stop and find the cause before anything else.
- **Simplicity.** Delete before adding. The best part is no part. A gain that adds large complexity
  must be large too.
- **Writing.** Write like a research note from those labs: the finding and its number in the first
  sentence, then the table, then the method in a paragraph, then the limits, then the one command
  that reproduces it. Short sentences. No adjective where a number would do.

**This is the only instruction file**, for every agent in every tool. `AGENTS.md` is a symlink to
it, so Cursor, Codex and Claude Code all load the same text and there is nothing to drift.

## The standard

Something Atlas or Sentiel can now detect, distinguish, explain, or know about its own limits, that
it could not before, shown by a number on named data.

Not files written. Not tests added. Not lines of code. Not architecture. Not process followed. If
you cannot name the number and the data it came from, no progress has been made, and saying that
plainly is the useful message.

## Research loop

1. **Start from a named limitation.** Not "improve Atlas". A thing it cannot see, distinguish or
   explain, taken from `FINDINGS.md` or `RESEARCH.md`, or found by looking at what the champion
   misses.
2. **Declare before running.** `experiments/<date>-<name>/DECLARATION.md`: the claim, what is
   measured, the control arm, the prediction, and what would kill it. If you cannot say what would
   kill it, you do not have a hypothesis yet.
3. **Develop on development data.** Iterate freely. Tune, retry, change your mind.
4. **Confirm once on held-out data**, before claiming anything. One run. If you look twice, say so
   and label the result development.
5. **Compare at equal budget.** 8 alerts per 8-hour shift unless the corpus demands otherwise. An
   attack counts as caught if a kept alert falls inside it. A detector that catches more by alerting
   more has not earned the comparison.
6. **Record the result in `FINDINGS.md`** with its status: held-out confirmed, development only, or
   refuted. Negative results go in. Then update `RESEARCH.md`: close the question, open the better
   one the answer reveals, or record why it cannot be done.
7. **Label what you built honestly:** engineering, extension, new capability, or new approach.

## Skills

Three skills live in `.claude/skills/`, tracked in git so they reach every machine and every tool.
Read the one that fits before you start, rather than rediscovering it.

- **`phos-experiment`** is the loop above made concrete: declaration, arms, recording, and how to
  update `FINDINGS.md` and `RESEARCH.md` so the next session starts further forward.
- **`phos-measure`** is running comparisons: declared arms through `scripts/run_arms.py`, the alert
  budget, corpus tiers and fetching, and the parallel test suite.
- **`phos-ship`** is landing work: suite, lint, format and types, proving a failure is pre-existing
  rather than yours, committing without data payloads, and pushing to PHOS Labs.

`.agents/` is gitignored. Do not put a skill there: it will not reach another machine, which is how
the previous set of 23 skills came to instruct scripts the December reset had deleted.

## Hard constraints

1. **Sealed data stays sealed.** Test data reserved for final scoring is never used during
   development. The reserved corpora live in an encrypted disk image outside this repository: never
   mount it, never look for its password, never read, list or print anything inside it.
2. **The frozen champion is not modified.** `atlas-v1-consistency` in
   `src/phos/atlas/consistency.py` is the baseline every new idea is measured against. Its published
   figures are HAI 21.03 42/50, HAI 22.04 53/58, HAI 23.05 36/52. Reproduce with
   `uv run python scripts/reproduce_v1.py`.
3. **Honest reporting.** No fabricated results. No inflated claims. A synthetic result is never
   presented as a real-world one. Failures are recorded as readily as successes.
4. **Never publish on your own initiative.** Publication is Elijah's decision and he says when.
   Day to day, push only to PHOS Labs (`elijahagumba/phoslabs`, which is `origin`). The public
   repository (`elijahagumba/phos`) is refreshed with `scripts/export_public.py`, only when he
   asks, and only after reading the diff: the exporter replaces rather than merges, and a
   wholesale include pattern has leaked a sealed family once already.
5. **Never touch credentials, keychains or password managers.**
6. **Engine capability changes need evidence.** Changing what a detector does is a research session
   with a declared experiment behind it, not a refactor.

## Commands

```bash
uv run python -m pytest -q          # full suite, parallel, about one minute
uv run ruff check
uv run ruff format --check
uv run mypy
uv run python scripts/reproduce_v1.py
```

Tests, lint, format and types all pass before work is called done. Quote what they printed,
including any failure that was already there.

## What not to build

New process. New gates. New templates. New role systems. New meta-documentation. New rules about
rules. New scoring rubrics, ladders or priority formulas. New directories whose contents are records
about work rather than the work. New instruction files, rule directories, or per-tool variants.

PHOS has done this before, at length. The old apparatus turned a detector that caught all nine slow
attacks, where the champion caught eight, into a result recorded as "refused", because two of its
declared bars were written so only one could ever be met. See `FINDINGS.md` section 7. Add process
only if it demonstrably stops a real mistake that has happened more than once. If you are about to
add one, **write a finding instead.**

## Reporting

Lead with what Atlas or Sentiel can now do that it could not before, and the number that shows it.
Then the honest limits: what is development only, what was not confirmed, what you did not get to.

Plain language. No jargon. No em dashes. Do not pad a thin result with method description. If the
answer is that the idea did not work, that is the first sentence, and it is a useful message.

Never call something a breakthrough without held-out evidence.

## Repo hygiene

- Keep files under 500 lines.
- Never commit data payloads, credentials or `.env`. Check with `git add -An <path>` first.
- Never add a `Co-Authored-By` trailer.
- Read a file before editing it.
- Run the project's own suite, not a subset you chose.
