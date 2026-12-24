#!/usr/bin/env python3
"""Score the champion and the range-rate checker on practice plants.

Writes ``eval_runs/scoreboard/<date>.json``. One hundred windows across the
public families, development seeds only. Eight alerts per eight-hour shift.
Three-way accuracy is ``not available`` on both arms, because neither decides
fault from tampering.

Usage::

    uv run python scripts/scoreboard.py
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from phos.scoreboard import run_scoreboard

_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    """Run the scoreboard and write today's report."""
    report = run_scoreboard()
    directory = _ROOT / "eval_runs" / "scoreboard"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{date.today().isoformat()}.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
