"""Quieter alerts on top of an already scored consistency arm.

Three filters, each using only inputs a real plant could supply. Persistence
reads scores at the current sample and earlier samples. Merging reads the
alert times and scores already raised. Scheduled context reads an operation
window declared before the run. ``consistency.py`` is not modified.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import datetime
from typing import Final

import numpy
from numpy.typing import NDArray

from phos.atlas.consistency import THRESHOLD

__all__ = [
    "context_keep",
    "merge_keep",
    "persist_samples",
    "persist_scores",
]

_Float32 = NDArray[numpy.float32]
_SECONDS_ROUND: Final = 0.5


def persist_samples(seconds: int, period_seconds: float) -> int:
    """Convert a persistence length in seconds to samples at this plant's period.

    The same rounding the champion windows use: half up, never below one sample.

    Args:
        seconds: How long a score must stay high, in seconds.
        period_seconds: Seconds between samples.

    Returns:
        The length in samples.

    Raises:
        ValueError: If the period is not positive or the length is negative.
    """
    if not period_seconds > 0:
        raise ValueError(f"a sample period must be positive seconds, got {period_seconds!r}")
    if seconds < 0:
        raise ValueError(f"a persistence length cannot be negative, got {seconds}")
    if seconds == 0:
        return 1
    return max(1, math.floor(seconds / period_seconds + _SECONDS_ROUND))


def persist_scores(scores: _Float32, persist: int) -> _Float32:
    """Zero a score until that signal has stayed above the threshold for ``persist`` samples.

    A sample at time ``t`` may use scores at ``t`` and earlier. A length of 1
    leaves the scores unchanged.

    Args:
        scores: Rows by signals, as ``feature_scores`` returns them.
        persist: Consecutive high samples required. At least 1.

    Returns:
        Scores with short spikes removed.

    Raises:
        ValueError: If ``persist`` is below 1.
    """
    if persist < 1:
        raise ValueError(f"persistence must be at least one sample, got {persist}")
    if persist == 1:
        return scores
    high = scores > THRESHOLD
    out = numpy.zeros_like(scores)
    run = numpy.zeros(scores.shape[1], dtype=numpy.int32)
    for row in range(scores.shape[0]):
        run = numpy.where(high[row], run + 1, 0)
        ready = run >= persist
        out[row, ready] = scores[row, ready]
    return out


def merge_keep(rows: Sequence[int], scores: Sequence[float], window: int) -> list[int]:
    """Keep one alert from each group whose times fall inside ``window`` samples.

    Alerts are grouped in time order. A later alert joins the current group
    when it sits at most ``window`` samples after the group's first alert.
    The kept alert is the strongest original time in the group.

    Args:
        rows: Sample index of each kept alert.
        scores: Strength of each kept alert, same order as ``rows``.
        window: Merge window in samples. Zero leaves every alert.

    Returns:
        Indices into ``rows`` of the alerts that remain, in time order.

    Raises:
        ValueError: If the two lists differ in length or the window is negative.
    """
    if len(rows) != len(scores):
        raise ValueError("merge needs one score for each alert")
    if window < 0:
        raise ValueError(f"a merge window cannot be negative, got {window}")
    if window == 0 or not rows:
        return list(range(len(rows)))
    order = sorted(range(len(rows)), key=lambda index: (rows[index], -scores[index]))
    kept: list[int] = []
    start = 0
    while start < len(order):
        group_start = rows[order[start]]
        end = start + 1
        while end < len(order) and rows[order[end]] - group_start <= window:
            end += 1
        best = max(order[start:end], key=lambda index: (scores[index], -rows[index]))
        kept.append(best)
        start = end
    kept.sort(key=lambda index: rows[index])
    return kept


def context_keep(
    times: Sequence[datetime],
    rows: Sequence[int],
    windows: Sequence[tuple[datetime, datetime]],
) -> list[int]:
    """Drop kept alerts whose time falls inside a declared operation window.

    Both ends of a window are included, matching the plant event that declared
    it. An alert outside every window stays.

    Args:
        times: Timestamp of each scored sample.
        rows: Sample index of each kept alert.
        windows: Declared ``(start, end)`` pairs, known before the run.

    Returns:
        Indices into ``rows`` of the alerts that remain, in the original order.
    """
    kept: list[int] = []
    for index, row in enumerate(rows):
        instant = times[row]
        if any(start <= instant <= end for start, end in windows):
            continue
        kept.append(index)
    return kept
