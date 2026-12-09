"""Run declared detector arms against a corpus, in parallel, with results cached by content.

The problem this solves, measured rather than assumed: 23 scripts in ``scripts/`` each re-derive
"load a corpus, fit, score, count what was caught", and together they are 17,323 lines. A session
that wants to test an idea therefore spends its time rebuilding plumbing, and a session that wants
to test *five* ideas runs them one after another because each wants a gigabyte of memory. Across a
long series of sessions that is the dominant cost, and it is paid again every time.

An arm here is a small declaration: which recordings to fit on, which to score, and which signal
columns to keep. The runner executes each arm in its own process (so memory is released between
arms and the arms cannot interfere), caches its result under a hash of everything that could change
it, and prints one table. Re-running is free, which is what makes iterating on the *analysis*
cheap rather than only on the detector.

**What this is not.** It is not a framework, it does not know what a detector is, and it adds no
gate. The champion is called through its own public functions. An arm that a person cannot read in
ten seconds is the wrong arm.

**It runs the champion, and only the champion.** An arm varies which recordings are fitted, which
are scored, and which columns survive; it cannot vary the detector. That is deliberate rather than
unfinished: `phos.eval.baseline_table.score_splits` already fits the champion *and* the three
published 2022 opponents in one pass at the same budget, and the published rows in
`eval_runs/v1/g1-baseline-table.md` come from it. A second implementation of that here would drift
from the first, which is the failure this repository has spent effort undoing. To compare a **new**
detector, add it to `score_splits` beside the opponents, where the published table already reads
from, and leave this runner alone.

So there are two tools and the boundary is worth remembering:

- `scripts/run_arms.py` answers *does this evidence help the champion*, and caches the answer.
- `phos.eval.baseline_table.score_splits` answers *how does the champion compare with a named
  opponent*, and is the path the published table uses.

Usage::

    uv run python scripts/run_arms.py arms.toml
    uv run python scripts/run_arms.py arms.toml --quiet
    uv run python scripts/run_arms.py arms.toml --clear-cache

Declaring one arm in TOML::

    [[arm]]
    name = "control"
    fit = "data/hai-23.05/hai-train*.csv"
    score = "data/hai-23.05/hai-test1.csv"
    score = "data/hai-23.05/hai-test2.csv"

Every scored file must be named together with its label file when the corpus keeps labels apart::

    [[arm]]
    name = "combined"
    fit = "data/haiend-23.05/end-train*.csv"
    score = ["data/haiend-23.05/end-test1.csv", "data/haiend-23.05/label-test1.csv"]
    score = ["data/haiend-23.05/end-test2.csv", "data/haiend-23.05/label-test2.csv"]
    keep = "^DM-"        # a regular expression over column names, or omit to keep all
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
import subprocess
import sys
import tomllib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

import numpy
import pandas

ROOT: Final = Path(__file__).resolve().parents[1]
for _entry in (ROOT, ROOT / "src"):
    if str(_entry) not in sys.path:
        sys.path.insert(0, str(_entry))

from phos.atlas import consistency  # noqa: E402
from phos.eval.baseline_table import (  # noqa: E402
    FileScore,
    SeriesGrid,
    _score_detector,
    aggregate_scores,
    grid_from_columns,
)

logger = logging.getLogger(__name__)

CACHE: Final = ROOT / ".arm-cache"
_TIMESTAMP_NAMES: Final = frozenset({"timestamp", "time"})


@dataclass(frozen=True)
class Arm:
    """One declared comparison arm.

    Attributes:
        name: Identifies the arm in the table and in the cache. Must be unique in a file.
        fit: Paths (globs allowed) whose rows the detector is fitted on. Must carry no labels.
        score: Scored recordings. Each entry is either a path, or a pair of ``(series, labels)``
            when the corpus keeps ground truth in a separate file.
        keep: Regular expression; only columns matching it are used. ``None`` keeps every column.
        drop: Regular expression; columns matching it are removed. Applied after `keep`.
    """

    name: str
    fit: tuple[str, ...]
    score: tuple[str | tuple[str, str], ...]
    keep: str | None = None
    drop: str | None = None

    def columns(self, names: Iterable[str]) -> list[str]:
        """Return the columns this arm uses, from a recording's own column names."""
        kept = [n for n in names if self.keep is None or re.search(self.keep, n)]
        if self.drop is not None:
            kept = [n for n in kept if not re.search(self.drop, n)]
        return kept


@dataclass
class ArmResult:
    """What one arm measured.

    Attributes:
        name: The arm's name.
        caught: Attack windows with a kept alert inside them.
        attacks: Attack windows scored.
        alerts: Kept alerts, all classes.
        quiet_alerts: Kept alerts landing where no attack is labelled.
        signals: Columns the arm used.
        live: Columns the fit found non-constant.
        files: Per-recording detail.
        error: Set when the arm could not run; the other fields are then meaningless.
    """

    name: str
    caught: int = 0
    attacks: int = 0
    alerts: int = 0
    quiet_alerts: int = 0
    signals: int = 0
    live: int = 0
    files: list[dict[str, object]] = field(default_factory=list)
    error: str | None = None

    @property
    def ok(self) -> bool:
        """Whether this arm produced a measurement."""
        return self.error is None


def load_arms(path: Path) -> tuple[Arm, ...]:
    """Read and validate an arms file.

    Raises:
        ValueError: On a duplicate name, a missing field, or an empty arm list.
    """
    document = tomllib.loads(path.read_text(encoding="utf-8"))
    raw = document.get("arm")
    if not raw:
        raise ValueError(f"{path}: no [[arm]] blocks")
    arms: list[Arm] = []
    seen: set[str] = set()
    for block in raw:
        name = block.get("name")
        if not isinstance(name, str) or not name:
            raise ValueError(f"{path}: an arm has no name")
        if name in seen:
            raise ValueError(f"{path}: {name!r} is declared twice")
        seen.add(name)
        fit = block.get("fit")
        score = block.get("score")
        if not fit or not score:
            raise ValueError(f"{path}: {name} needs both 'fit' and 'score'")
        arms.append(
            Arm(
                name=name,
                fit=tuple(fit) if isinstance(fit, list) else (fit,),
                score=_score_entries(score, path, name),
                keep=block.get("keep"),
                drop=block.get("drop"),
            )
        )
    return tuple(arms)


def _score_entries(raw: object, path: Path, name: str) -> tuple[str | tuple[str, str], ...]:
    """Normalise ``score`` into a tuple of paths or ``(series, labels)`` pairs.

    TOML gives a bare string for one entry, a list for several, and a nested list for a pair, so
    all three shapes arrive here. A pair is the only way a corpus that keeps ground truth in its
    own file can be scored, which is the HAI 23.05 layout.

    Raises:
        ValueError: On a shape that is none of the three.
    """
    if isinstance(raw, str):
        return (raw,)
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"{path}: {name}'s 'score' is neither a path nor a list")
    entries: list[str | tuple[str, str]] = []
    for item in raw:
        if isinstance(item, str):
            entries.append(item)
        elif isinstance(item, list) and len(item) == 2 and all(isinstance(v, str) for v in item):
            entries.append((item[0], item[1]))
        else:
            raise ValueError(
                f"{path}: {name}'s 'score' holds {item!r}, which is not a path or pair"
            )
    return tuple(entries)


def _paths(patterns: Sequence[str]) -> list[Path]:
    """Expand each pattern to sorted matching paths, refusing one that matches nothing.

    Patterns are relative to the repository root, which is how the arms files in `experiments/`
    are written. An absolute pattern is also accepted and used as given, which is what makes a
    temporary directory usable in a test without the test having to know where the repo is.
    """
    found: list[Path] = []
    for pattern in patterns:
        candidate = Path(pattern)
        if candidate.is_absolute():
            matched = [candidate] if candidate.is_file() else []
        else:
            matched = sorted(ROOT.glob(pattern))
        if not matched:
            raise ValueError(f"{pattern!r} matches no file")
        found.extend(matched)
    return found


def _stamp_column(frame: pandas.DataFrame) -> str:
    for column in frame.columns:
        if str(column).strip().lower() in _TIMESTAMP_NAMES:
            return str(column)
    raise ValueError("a recording has no timestamp column")


def _grid(
    frame: pandas.DataFrame, columns: Sequence[str], labels: Sequence[int] | None
) -> SeriesGrid:
    """Build a grid from a frame. ``labels=None`` means the whole recording is attack-free."""
    stamps = pandas.to_datetime(frame[_stamp_column(frame)], utc=True)
    values = (
        frame[list(columns)].apply(pandas.to_numeric, errors="coerce").to_numpy(dtype=numpy.float64)
    )
    attack = [False] * len(frame) if labels is None else [bool(v) for v in labels]
    return grid_from_columns(
        [stamp.to_pydatetime() for stamp in stamps],
        list(columns),
        values,
        attack,
        [False] * len(frame),
    )


def _all_paths(arm: Arm) -> list[Path]:
    """Return every file an arm's number depends on: fit recordings, series and label files.

    Missing the label file here is not a cache inefficiency, it is a way to fabricate a result:
    editing ground truth and rerunning would silently return the previous number. Both halves of a
    ``(series, labels)`` pair are therefore hashed.
    """
    paths = list(_paths(arm.fit))
    for item in arm.score:
        paths.append(Path(_series(item)))
        labels = _labels_of(item)
        if labels is not None:
            paths.append(Path(labels))
    return paths


def _signature(arm: Arm) -> str:
    """Hash everything that could change an arm's number, so a cache hit is never a guess."""
    digest = hashlib.sha256()
    digest.update(arm.name.encode())
    for section in (arm.fit, (str(item) for item in arm.score)):
        for item in section:
            digest.update(str(item).encode())
    digest.update(f"{arm.keep!r}{arm.drop!r}".encode())
    for path in _all_paths(arm):
        stat = path.stat()
        digest.update(f"{path}:{stat.st_size}:{stat.st_mtime_ns}".encode())
    digest.update(Path(__file__).read_bytes())
    return digest.hexdigest()[:16]


def _series(item: str | tuple[str, str]) -> str:
    return item if isinstance(item, str) else item[0]


def _labels_of(item: str | tuple[str, str]) -> str | None:
    return None if isinstance(item, str) else item[1]


def run_arm(arm: Arm) -> ArmResult:
    """Fit the frozen champion on ``arm.fit`` and score every recording in ``arm.score``."""
    result = ArmResult(arm.name)
    try:
        fit_frames = [pandas.read_csv(path) for path in _paths(arm.fit)]
        first = [
            str(c) for c in fit_frames[0].columns if str(c).strip().lower() not in _TIMESTAMP_NAMES
        ]
        columns = arm.columns(first)
        if not columns:
            raise ValueError(f"{arm.name}: no column survives keep/drop")
        result.signals = len(columns)
        train = [_grid(frame, columns, None) for frame in fit_frames]
        model = consistency.fit(
            [consistency.TrainFile(values=grid.values, attack=grid.attack) for grid in train]
        )
        result.live = int(model.live.size)
        files: list[FileScore] = []
        for item in arm.score:
            series = pandas.read_csv(_series(item))
            answers = _labels_of(item)
            labels = (
                None if answers is None else [int(v) for v in pandas.read_csv(answers)["label"]]
            )
            if labels is not None and len(labels) != len(series):
                raise ValueError(
                    f"{_series(item)}: {len(series)} rows against {len(labels)} labels"
                )
            grid = _grid(series, columns, labels)
            seconds = numpy.asarray([s.timestamp() for s in grid.timestamps], dtype=numpy.float64)
            rows, cols, values = consistency.budget_alerts(
                consistency.events(consistency.feature_scores(model, grid.values)), seconds
            )
            alerts = [
                (int(r), grid.features[int(c)], float(v))
                for r, c, v in zip(rows, cols, values, strict=True)
            ]
            files.append(
                FileScore(_series(item), (_score_detector("atlas-v1-consistency", alerts, grid),))
            )
            inside = sum(1 for r, _c, _v in alerts if bool(grid.attack[r]))
            result.alerts += len(alerts)
            result.quiet_alerts += len(alerts) - inside
            result.files.append(
                {
                    "file": _series(item),
                    "alerts": len(alerts),
                    "inside_attack": inside,
                    "quiet": len(alerts) - inside,
                }
            )
        aggregate = aggregate_scores(files)[0]
        result.caught = aggregate.caught
        result.attacks = aggregate.attacks
    except (OSError, ValueError, KeyError) as error:
        result.error = f"{type(error).__name__}: {error}"
    return result


def _run_child(arm: Arm) -> ArmResult:
    """Execute one arm in this process and print its result as JSON, for the parent to collect."""
    result = run_arm(arm)
    print(json.dumps(result.__dict__))
    return result


def _collect(arms: Sequence[Arm], *, jobs: int) -> list[ArmResult]:
    """Run arms, reusing a cached result when the arm and its inputs are unchanged."""
    CACHE.mkdir(exist_ok=True)
    pending: list[tuple[Arm, Path]] = []
    results: dict[str, ArmResult] = {}
    for arm in arms:
        path = CACHE / f"{_signature(arm)}.json"
        if path.is_file():
            payload = json.loads(path.read_text(encoding="utf-8"))
            results[arm.name] = ArmResult(**payload)
            logger.info("cached  %s", arm.name)
        else:
            pending.append((arm, path))
    running: list[tuple[Arm, Path, subprocess.Popen[str]]] = []
    while pending or running:
        while pending and len(running) < jobs:
            arm, path = pending.pop(0)
            logger.info("run     %s", arm.name)
            process = subprocess.Popen(
                [sys.executable, __file__, "--child", _encode(arm)],
                stdout=subprocess.PIPE,
                text=True,
            )
            running.append((arm, path, process))
        arm, path, process = running.pop(0)
        out, _err = process.communicate()
        if process.returncode != 0 or not out.strip():
            results[arm.name] = ArmResult(arm.name, error=f"exit {process.returncode}")
            continue
        payload = json.loads(out.strip().splitlines()[-1])
        results[arm.name] = ArmResult(**payload)
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return [results[arm.name] for arm in arms]


def _encode(arm: Arm) -> str:
    return json.dumps(
        {
            "name": arm.name,
            "fit": list(arm.fit),
            "score": [list(i) if isinstance(i, tuple) else i for i in arm.score],
            "keep": arm.keep,
            "drop": arm.drop,
        }
    )


def _decode(text: str) -> Arm:
    payload = json.loads(text)
    return Arm(
        name=payload["name"],
        fit=tuple(payload["fit"]),
        score=tuple(tuple(item) if isinstance(item, list) else item for item in payload["score"]),
        keep=payload["keep"],
        drop=payload["drop"],
    )


def _table(results: Sequence[ArmResult]) -> str:
    """Render the comparison. The champion's own row has to be present to mean anything."""
    lines = [
        "| arm | signals | live | caught | alerts | quiet |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for item in results:
        if not item.ok:
            lines.append(f"| {item.name} | - | - | FAILED | - | - |")
            continue
        lines.append(
            f"| {item.name} | {item.signals} | {item.live} | "
            f"**{item.caught}/{item.attacks}** | {item.alerts} | {item.quiet_alerts} |"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Run an arms file. Returns a process exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arms", nargs="?", help="the TOML file declaring the arms")
    parser.add_argument("--jobs", type=int, default=2, help="arms running at once (memory-bound)")
    parser.add_argument(
        "--quiet", action="store_true", help="print only the table, without per-arm progress"
    )
    parser.add_argument("--clear-cache", action="store_true", help="forget every cached result")
    parser.add_argument("--child", help=argparse.SUPPRESS)
    arguments = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.WARNING if arguments.quiet else logging.INFO, format="%(message)s"
    )
    if arguments.child is not None:
        _run_child(_decode(arguments.child))
        return 0
    if arguments.clear_cache:
        for path in CACHE.glob("*.json"):
            path.unlink()
        print(f"cleared {CACHE.relative_to(ROOT)}")
        return 0
    if arguments.arms is None:
        parser.error("an arms file is required unless --clear-cache")
    try:
        arms = load_arms(Path(arguments.arms))
    except (OSError, ValueError, tomllib.TOMLDecodeError) as error:
        print(f"{error}", file=sys.stderr)
        return 2
    results = _collect(arms, jobs=max(1, arguments.jobs))
    print()
    print(_table(results))
    failed = [item.name for item in results if not item.ok]
    if failed:
        for item in results:
            if not item.ok:
                print(f"\n{item.name}: {item.error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
