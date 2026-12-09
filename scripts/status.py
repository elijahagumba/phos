"""Print where PHOS actually stands, from the files that already hold the answers.

A session that begins by reading `MISSION.md`, `FINDINGS.md` and `RESEARCH.md` cold spends its
first hour reconstructing context that is already written down. This prints the part that changes:
which limits are open, what has been measured recently, what is in flight, and what the champion
scores. It reads nothing that a person did not already commit, and it holds no state of its own,
so it cannot drift from the record the way a tracker does.

Deliberately not a dashboard, a database or a gate. Regenerating it is free, and if it is ever
wrong the fix is to correct `FINDINGS.md`, not this script.

Usage::

    uv run python scripts/status.py
    uv run python scripts/status.py --limits      # open limits only
    uv run python scripts/status.py --recent 10   # last N experiments
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[1]
FINDINGS: Final = ROOT / "FINDINGS.md"
RESEARCH: Final = ROOT / "RESEARCH.md"
EXPERIMENTS: Final = ROOT / "experiments"

#: A limit row in ``FINDINGS.md`` section 5: ``| **L1** | claim | why | what would lift it |``.
_LIMIT_ROW: Final = re.compile(r"^\|\s*\*\*(L\d+)\*\*\s*\|(.+?)\|(.+?)\|(.+?)\|\s*$")

#: A question in ``RESEARCH.md``: ``**3. Does it ...**`` or ``**3. ~~...~~**`` for a closed one.
_QUESTION: Final = re.compile(r"^\*\*(\d+[a-z]?)\.\s*(.+?)$")


@dataclass(frozen=True)
class Limit:
    """One open limitation, as recorded.

    Attributes:
        number: Its identifier, such as ``L6``.
        claim: What PHOS cannot do.
        lift: What would remove the limitation.
    """

    number: str
    claim: str
    lift: str


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def limits(path: Path = FINDINGS) -> list[Limit]:
    """Read the limit table from ``FINDINGS.md``.

    Returns:
        Every row of section 5's table, in the order written. An empty list when the section or
        its table cannot be found, which the caller reports rather than hiding.
    """
    found: list[Limit] = []
    in_section = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## 5."):
            in_section = True
            continue
        if in_section and line.startswith("## "):
            break
        if not in_section:
            continue
        match = _LIMIT_ROW.match(line)
        if match is None:
            continue
        number, claim, _why, lift = match.groups()
        found.append(Limit(number=number.replace("*", ""), claim=claim.strip(), lift=lift.strip()))
    return found


def questions(path: Path = RESEARCH) -> list[tuple[str, str, bool]]:
    """Read the numbered questions from ``RESEARCH.md``.

    Returns:
        ``(number, text, open)`` per question. A question whose text is struck through counts as
        closed, which is how an answered question stays visible instead of being deleted.
    """
    found: list[tuple[str, str, bool]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _QUESTION.match(line)
        if match is None:
            continue
        number, text = match.groups()
        closed = text.lstrip().startswith("~~")
        clean = text.replace("~~", "").replace("**", "").strip()
        found.append((number, clean[:110], not closed))
    return found


def experiments(limit: int) -> list[tuple[str, str]]:
    """Return the ``limit`` most recently modified experiment folders, newest first.

    Returns:
        ``(folder, status)`` pairs. The status is the first status-shaped sentence in the folder's
        result file, or ``"no result yet"`` when there is none, which is the state worth seeing.
    """
    if not EXPERIMENTS.is_dir():
        return []
    folders = sorted(
        (path for path in EXPERIMENTS.iterdir() if path.is_dir()),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )[:limit]
    rows: list[tuple[str, str]] = []
    for folder in folders:
        status = "no result yet"
        for name in ("RESULTS.md", "ROBUSTNESS.md", "PAIRS.md"):
            candidate = folder / name
            if candidate.is_file():
                status = f"{name} present"
                text = candidate.read_text(encoding="utf-8")
                for marker in (
                    "development only",
                    "Development only",
                    "held-out confirmed",
                    "refuted",
                ):
                    if marker.lower() in text.lower():
                        status = marker.lower()
                        break
                break
        rows.append((folder.name, status))
    return rows


def champion() -> str:
    """Return the frozen champion's file digest and whether it is modified.

    A champion that has been edited since its last commit is the one thing here that invalidates
    every number on the scoreboard, so it is checked rather than assumed.
    """
    path = ROOT / "src" / "phos" / "atlas" / "consistency.py"
    try:
        changed = subprocess.run(
            ["git", "status", "--porcelain", "--", path.relative_to(ROOT).as_posix()],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
    except OSError:
        return "unchecked (git unavailable)"
    return "MODIFIED, every number is suspect" if changed else "unmodified"


def _render(show_limits: bool, recent: int) -> str:
    lines: list[str] = []
    open_questions = [item for item in questions() if item[2]]
    closed = [item for item in questions() if not item[2]]
    lines.append(f"Frozen champion: {champion()}")
    lines.append("")
    lines.append(f"Questions: {len(open_questions)} open, {len(closed)} answered")
    for number, text, _open in open_questions:
        lines.append(f"  {number:>4}. {text}")
    if show_limits:
        lines.append("")
        rows = limits()
        lines.append(f"Limits: {len(rows)} recorded")
        for item in rows:
            lines.append(f"  {item.number:<4} {item.claim[:78]}")
            lines.append(f"       lift: {item.lift[:74]}")
    lines.append("")
    recent_rows = experiments(recent)
    lines.append(f"Experiments: {len(list(EXPERIMENTS.glob('*')))} folders, {recent} most recent")
    for name, status in recent_rows:
        lines.append(f"  {name:<42} {status}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Print the current state. Returns a process exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limits", action="store_true", help="include the limit table")
    parser.add_argument("--recent", type=int, default=6, help="how many recent experiments")
    arguments = parser.parse_args(argv)
    for required in (FINDINGS, RESEARCH):
        if not required.is_file():
            print(f"{required.name} is missing; this script reads the record, it does not make one")
            return 2
    print(_render(arguments.limits, max(1, arguments.recent)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
