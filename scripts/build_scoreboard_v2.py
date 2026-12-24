#!/usr/bin/env python3
"""Write the scoreboard v2 pool on the diagnosis FIT/CHECK split.

Usage::

    uv run python scripts/build_scoreboard_v2.py
"""

from __future__ import annotations

import json
from pathlib import Path

from phos.scoreboard_v2 import build_pool, pool_document

_ROOT = Path(__file__).resolve().parents[1]
_OUT = _ROOT / "experiments" / "2026-12-24-two-way" / "pool.json"


def main() -> None:
    """Draw the 100 plants and write the pool."""
    document = pool_document(build_pool())
    _OUT.parent.mkdir(parents=True, exist_ok=True)
    _OUT.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    print(_OUT)
    print(document["counts"])


if __name__ == "__main__":
    main()
