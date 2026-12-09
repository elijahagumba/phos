"""E-0025 diagnostic: is HAIEnd an easier recording, or does it carry different evidence?

Internal-only caught 48/52 against the control's 36/52. Before that can be read as *the
controller's internal state carries the signal*, one confound has to be excluded: the second
recording might simply be a quieter plant, in which case any detector would score higher on it
and the champion's gain would say nothing about which points were subscribed.

The test is a detector with no idea what a control loop is. ``simple-minmax`` (Wolsing et al.,
ESORICS 2022, the opponent already in the published table) knows only each signal's attack-free
range. If it *also* improves by a similar margin on HAIEnd, the recording is easier and the
champion's gain is not evidence. If it does not improve, the gain is specific to a detector that
models relations between signals, which is the claim.

The same fit/score path as the clean table (``score_splits``) is used so the comparison is against
the published opponent rather than a reconstruction of it.

Writes ``confound.json``. Development only.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scripts.measure_haiend_internal import (  # noqa: E402
    OUT,
    TestFrame,
    TrainFrame,
    _grid,
    _single,
    _union,
)

from phos.eval.baseline_table import (  # noqa: E402
    aggregate_scores,
    benign_matrix,
    score_splits,
)

logger = logging.getLogger(__name__)


def _row(
    name: str,
    fit: list[TrainFrame],
    scored: list[TestFrame],
) -> dict[str, object]:
    """Fit the published simple baselines on one recording and score it."""
    grids = [_grid(frame, frame_signals, None) for frame, frame_signals in fit]
    features, matrix, excluded = benign_matrix(grids)
    tests = [
        (series, _grid(frame, frame_signals, labels))
        for series, frame, labels, frame_signals in scored
    ]
    facts, files = score_splits(
        features, matrix, (grids[0].timestamps[0], grids[-1].timestamps[-1]), tests
    )
    rows = {score.detector: score for score in aggregate_scores(files)}
    logger.info(
        "%s: %d benign rows, %d signals, %d excluded; %s",
        name,
        facts.train_rows,
        facts.atlas_signals,
        excluded,
        ", ".join(f"{key} {value.caught}/{value.attacks}" for key, value in rows.items()),
    )
    return {
        "arm": name,
        "train_rows": facts.train_rows,
        "signals": facts.atlas_signals,
        "detectors": {
            key: {
                "caught": value.caught,
                "attacks": value.attacks,
                "alerts": value.alerts,
            }
            for key, value in rows.items()
        },
    }


def main() -> int:
    """Score the published opponents on every recording and write the comparison."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    arms: list[dict[str, object]] = []
    for name in ("control", "internal", "measurement", "logic", "union"):
        fit, scored = _union() if name == "union" else _single(name)
        arms.append(_row(name, fit, scored))
    payload: dict[str, object] = {"arms": arms, "development_only": True}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "confound.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    for arm in arms:
        print(arm["arm"], json.dumps(arm["detectors"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
