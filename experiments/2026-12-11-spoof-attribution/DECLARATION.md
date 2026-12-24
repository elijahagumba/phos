# Spoof attribution — where does each surviving alert sit?

Declared 11 December 2026, before any alert list is re-emitted and before any kept alert's row
or column is read. This is `RESEARCH.md` item 10. HAI 23.05 is a seen corpus. Every number is
development only. This declaration does not score an arm.

## The claim

Of the 72 alerts the one-pass spoof keeps on HAI 23.05, 40 sit on a column the moved-column
rule left alone, 24 sit on a column that rule replaced, and 8 are present only because the
shift's eight slots filled differently.

## What is measured

The arms already scored on 10 December, not a new detector. Control is
`experiments/2026-12-10-adaptive-spoof/arm-hai-C.json`: 36 of 52, 73 alerts, 33 quiet. The
spoof is `arm-hai-S1.json`: 33 of 52, 72 alerts, 35 quiet. Both files carry, per attack, the
catch flag and the names of the columns `_moved` replaced. Neither file carries the kept
alerts' rows and columns. The three categories cannot be assigned by re-reading them.

## The method

Re-emit both alert lists by running arms C and S1 again through
`scripts/measure_adaptive_spoof.py`, on HAI only. Reuse its loader, `_moved`, `_spoof`, and
`_champion_cells`. Do not change the moved-column rule, the one call to `loop_expectation` on
the unmodified recording, the clip, or `budget_alerts`. Do not write a second scoring path.

A kept alert is one triple `(file, row, column)` from `_champion_cells`: the row and column
`budget_alerts` actually keeps, including a spare second alert when that function emits one.
The column is the feature name at that index.

The replaced set for a row is the `moved` list `_moved` returns for the label run that
contains the row. Runs are `_spans` on the attack mask, the same runs the 10 December file
records. A row outside every run has an empty replaced set. A column is replaced only when
its name is in that list.

The same event was kept in the control when arm C's re-emitted list contains the same
`(file, row, column)`. Presence is enough. Order in the list is not.

Assign each of the 72 spoof alerts to exactly one category, in this order:

1. **budget_moved.** The triple is absent from the control's kept list. The alert is in the
   spoof's eight-per-shift set only because other events changed and the slots filled
   differently.
2. **on_replaced_column.** The triple is in the control list, and the column is in the
   replaced set for the run that contains the row.
3. **on_untouched_column.** The triple is in the control list, and the column is not in that
   replaced set. This includes every quiet alert the control also kept, because the spoof
   does not edit rows outside an attack run.

An alert is **unassigned** only when it has no file, no row, or no column name, or when the
column name is not in that file's feature list. It is not forced into the three. Two runs
cannot contain the same row: `_spans` splits contiguous label-1 runs.

Before any category is counted, the re-emitted control must be 36 of 52, 73 alerts, 33 quiet,
and the re-emitted spoof must be 33 of 52, 72 alerts, 35 quiet. If either row misses, the
lists are not the 10 December arms, the status is blocked, and no split is claimed.

`alerts_attributed` is the number of spoof alerts assigned, including unassigned. It equals
the sum of the categories, and it equals 72 or the assignment rule failed.

## The prediction, written before looking

| category | alerts |
|---|---:|
| on_untouched_column | 40 |
| on_replaced_column | 24 |
| budget_moved | 8 |
| sum | 72 |

The spoof edits only inside attack runs, and 35 of the 72 alerts are quiet, so most alerts
cannot sit on a replaced column. The quiet count rose by 2 against the control, and the
catch moved by four losses and one gain, so the budget reshuffle is a handful of alerts, not
the bulk. The one-pass replacement is not a fixed point: a median of 4 columns per window
were each predicted from columns that were themselves replaced. That residual is why the
prediction puts 24 alerts on replaced columns and only a few in-attack alerts on columns the
rule left alone.

## What would kill it

The stored arm files do not carry `(file, row, column)`. That kill fires on the artefacts as
they stand, which is why the method re-emits instead of re-reading. If the re-emitted lists
still cannot assign every alert, `unassigned` is the result and the three-way claim is dead.

The claim is also dead if the three categories do not sum to 72, if the re-emitted rows do
not reproduce 36 of 52 and 33 of 52, or if `budget_moved` is the largest of the three. The
last of those would mean the surviving alerts are a budget artefact. Neither redundancy nor
a local failure of the spoof would be what the 33 catches are.

## What this cannot show

HAI 23.05 is seen. Nothing here is held out. The spoof edits a log after the fact and holds
the fitted model. It does not say what a live attacker, or any other plant, would leave
behind.
