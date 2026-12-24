"""Two-way labels: the plant changed, or a reading is wrong.

The plant changed when a departure travelled along a learned link.
Otherwise the reading is wrong. The baseline uses member count only.
``consistency.py`` is not modified.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from phos.atlas.three_way import CaughtEvent, RuleParams, _departing, _fault

__all__ = [
    "BASELINE_NAME",
    "PLANT_CHANGED",
    "READING_WRONG",
    "RESULT_NAME",
    "SLACKS",
    "baseline_label",
    "choose_slack",
    "propagation_label",
    "true_class",
]

RESULT_NAME: Final = "propagation-two-way"
BASELINE_NAME: Final = "one-signal-baseline"
PLANT_CHANGED: Final = "plant_changed"
READING_WRONG: Final = "reading_wrong"
SLACKS: Final = (0, 5, 15, 30, 60)


def true_class(kind: str) -> str | None:
    """Score class from the pool class. Normal plants are not scored."""
    if kind == "process_fault":
        return PLANT_CHANGED
    if kind in {"instrument_fault", "tampering"}:
        return READING_WRONG
    return None


def baseline_label(members: Sequence[int]) -> str:
    """One distinct member signal is a wrong reading. Two or more is a plant change."""
    if len({int(column) for column in members}) <= 1:
        return READING_WRONG
    return PLANT_CHANGED


def propagation_label(event: CaughtEvent, slack: int) -> str:
    """Plant changed when the first departure travelled along a learned link."""
    params = RuleParams(slack=slack, freeze_ratio=0.0, train_floor=0.0, replay_gap=0.1)
    departing = _departing(event)
    if _fault(event, params, departing) is not None:
        return PLANT_CHANGED
    return READING_WRONG


def choose_slack(
    pairs: Sequence[tuple[CaughtEvent, str]],
) -> tuple[int, float]:
    """Pick the FIT slack with the highest accuracy. A tie goes to the smaller slack."""
    best_slack = SLACKS[0]
    best_accuracy = -1.0
    for slack in SLACKS:
        assigned = [propagation_label(event, slack) for event, _truth in pairs]
        correct = sum(
            int(label == truth) for label, (_event, truth) in zip(assigned, pairs, strict=True)
        )
        accuracy = (correct / len(pairs)) if pairs else 0.0
        if accuracy > best_accuracy:
            best_accuracy = accuracy
            best_slack = slack
    return best_slack, best_accuracy
