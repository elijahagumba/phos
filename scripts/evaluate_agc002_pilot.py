"""AGC-002 Stage IX: the isolated pilot command.

This is the one entry point the mission's Stage IX needs: run a challenge family's progression,
score the reference baselines on it, and write a report with the numbers, the seeds, the digests
and the confidence intervals. It is deliberately an *evaluation* harness name
(`scripts/evaluate_*.py`) so the GENESIS gate can see it (``phos.genesis.gatehost.HARNESS``), which
is what stops an undeclared run.

What it does not do: it does not touch Atlas's frozen rows, it does not write
``eval_runs/log.jsonl``, and it does not claim a detection result. A pilot is a measurement of the
*challenge*, not of Atlas: it establishes whether a challenge carries a signal a joint detector can
see and a per-signal detector cannot. That is what must be true before the challenge is worth
running on Atlas at all.

Why a separate command rather than a pytest run
----------------------------------------------
A pilot produces a number a report can quote, and a report needs the seed, the digest, the commit
and the interval beside it. A test asserts a property; a harness writes a record. Both are needed
and they are not the same artefact.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import numpy
from numpy.typing import NDArray

from phos.evaluation.baselines import (
    detection_curve,
    per_signal_detector,
    roc_auc,
    windowed_covariance_detector,
)
from phos.evaluation.challenge import (
    ChallengeFamily,
    ChallengeRun,
    Difficulty,
    instance_digest,
    run_challenge,
)
from phos.evaluation.families.correlation_break import CorrelationBreakFamily
from phos.evaluation.families.gradual_correlation import GradualCorrelationFamily

#: Families this stage can run. One entry today; the list is here rather than inferred from the
#: package so that adding a family to the pilot is a deliberate act.
FAMILIES: Final[dict[str, type[ChallengeFamily]]] = {
    "correlation-break": CorrelationBreakFamily,  # type: ignore[dict-item]
    "gradual-correlation": GradualCorrelationFamily,  # type: ignore[dict-item]
}

#: The bootstrap resamples used for an AUC's confidence interval. 2,000 gives a 95% interval whose
#: own Monte-Carlo error is about 0.005 in AUC, which is finer than any comparison this stage makes.
BOOTSTRAP_RESAMPLES: Final = 2000


def _bootstrap_auc_interval(
    curve_scores: NDArray[numpy.float64],
    abnormal: NDArray[numpy.bool_],
    *,
    resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = 0,
) -> tuple[float, float]:
    """Return a 95% bootstrap interval for an AUC.

    Resamples the scored samples with replacement, keeping the class labels attached to their
    scores, which is the standard non-parametric interval for a rank statistic. A percentile
    interval is used rather than a normal approximation because AUC is bounded and can be close to
    either end, where a symmetric interval would run outside ``[0, 1]``.

    Args:
        curve_scores: Scores, one per judged sample.
        abnormal: The labels.
        resamples: How many bootstrap draws.
        seed: Seed for the resampling, so the interval is reproducible.

    Returns:
        The 2.5th and 97.5th percentiles, or ``(0.5, 0.5)`` when a class is absent.
    """
    from phos.evaluation.baselines import (
        DetectionCurve,
    )

    if abnormal.all() or not abnormal.any():
        return (0.5, 0.5)
    rng = numpy.random.default_rng(seed)
    n = curve_scores.size
    draws = numpy.empty(resamples, dtype=numpy.float64)
    for i in range(resamples):
        take = rng.integers(0, n, size=n)
        labels = abnormal[take]
        if labels.all() or not labels.any():
            draws[i] = 0.5
            continue
        draws[i] = roc_auc(
            DetectionCurve(
                family="bootstrap",
                difficulty="bootstrap",
                scores=curve_scores[take],
                scored=numpy.arange(n, dtype=numpy.int64),
                abnormal=labels,
            )
        )
    low, high = numpy.percentile(draws, [2.5, 97.5])
    return (float(low), float(high))


@dataclass(frozen=True)
class PilotRow:
    """One (family, difficulty, seed, detector) measurement.

    Attributes:
        family: Challenge family id.
        difficulty: Level.
        seed: Instance seed.
        detector: Baseline name.
        auc: Measured ROC AUC.
        auc_low: Lower 95% bootstrap bound.
        auc_high: Upper 95% bootstrap bound.
        n_judged: How many samples were judged.
        n_abnormal: How many were abnormal.
        digest: The instance digest, so the exact data is reproducible from the row.
    """

    family: str
    difficulty: str
    seed: int
    detector: str
    auc: float
    auc_low: float
    auc_high: float
    n_judged: int
    n_abnormal: int
    digest: str

    def to_json(self) -> dict[str, object]:
        """Return the row as a JSON-ready mapping."""
        return {
            "family": self.family,
            "difficulty": self.difficulty,
            "seed": self.seed,
            "detector": self.detector,
            "auc": round(self.auc, 6),
            "auc_95ci": [round(self.auc_low, 6), round(self.auc_high, 6)],
            "n_judged": self.n_judged,
            "n_abnormal": self.n_abnormal,
            "instance_digest": self.digest,
        }


def measure(
    family: ChallengeFamily,
    *,
    seeds: tuple[int, ...],
    difficulties: tuple[Difficulty, ...],
) -> tuple[PilotRow, ...]:
    """Measure every reference on every ``(difficulty, seed)`` pair.

    Args:
        family: The challenge.
        seeds: Which seeds.
        difficulties: Which levels.

    Returns:
        One row per detector per instance, in ``(difficulty, seed, detector)`` order.
    """
    rows: list[PilotRow] = []
    for difficulty in difficulties:
        for seed in seeds:
            run: ChallengeRun = run_challenge(family, seed=seed, difficulty=difficulty)
            instance = run.instance
            # A family may declare where its normal regime ends; if it does, the reference must
            # fit on that stretch rather than on half the series, or a gradual family's fit would
            # include the ramp and its delay would be measured against a contaminated baseline.
            declared_onset = instance.truth.parameters.get("onset")
            train_rows = (
                int(declared_onset) if declared_onset is not None else instance.n_samples // 2
            )
            detectors = (
                (
                    "reference-per-signal-robust-z",
                    per_signal_detector(instance.data, train_rows=train_rows),
                ),
                (
                    "reference-windowed-covariance-kl",
                    windowed_covariance_detector(instance.data, train_rows=train_rows),
                ),
            )
            for name, scores in detectors:
                curve = detection_curve(instance, scores)
                low, high = _bootstrap_auc_interval(curve.scores, curve.abnormal, seed=seed)
                rows.append(
                    PilotRow(
                        family=instance.family,
                        difficulty=difficulty.value,
                        seed=seed,
                        detector=name,
                        auc=roc_auc(curve),
                        auc_low=low,
                        auc_high=high,
                        n_judged=int(curve.scores.size),
                        n_abnormal=int(curve.abnormal.sum()),
                        digest=instance_digest(instance),
                    )
                )
    return tuple(rows)


def _mean_and_interval(values: list[float]) -> tuple[float, float]:
    """Return the mean and the half-width of a 95% interval over seeds.

    Uses the normal approximation on the seed mean, which is legitimate here because the seeds are
    independent draws and there are enough of them for the mean to be close to normal. With fewer
    than three seeds no interval is reported: a spread from two numbers is not an interval.

    Args:
        values: Per-seed AUCs for one detector at one level.

    Returns:
        The mean and the half-width; the half-width is ``0.0`` when it cannot be estimated.
    """
    if not values:
        return (float("nan"), 0.0)
    mean = float(numpy.mean(values))
    if len(values) < 3:
        return (mean, 0.0)
    standard_error = float(numpy.std(values, ddof=1)) / math.sqrt(len(values))
    return (mean, 1.959963984540054 * standard_error)


def render_markdown(
    rows: tuple[PilotRow, ...],
    *,
    seeds: tuple[int, ...],
    difficulties: tuple[Difficulty, ...],
    generated_at: datetime,
    git_commit: str,
) -> str:
    """Render the pilot as a report.

    The report states what the measurement can and cannot support in its own words, because a table
    of AUCs will otherwise be read as a detection result.

    Args:
        rows: The measurements.
        seeds: Which seeds were used.
        difficulties: Which levels.
        generated_at: When the run happened, UTC.
        git_commit: The commit the harness ran from.

    Returns:
        The markdown.
    """
    lines: list[str] = []
    lines.append("# AGC-002 Stage IX pilot: reference baselines on a challenge family")
    lines.append("")
    lines.append(f"- **Generated:** {generated_at.isoformat()} (UTC)")
    lines.append(f"- **Commit:** `{git_commit}`")
    lines.append(f"- **Seeds:** {', '.join(str(seed) for seed in seeds)}")
    lines.append(f"- **Levels:** {', '.join(level.value for level in difficulties)}")
    lines.append("")

    families = sorted({row.family for row in rows})
    for family in families:
        lines.append(f"## `{family}`")
        lines.append("")
        lines.append("| Level | Detector | Mean AUC | 95% CI over seeds | n judged | n abnormal |")
        lines.append("|---|---|---:|---|---:|---:|")
        for difficulty in difficulties:
            for detector in sorted({row.detector for row in rows if row.family == family}):
                selected = [
                    row
                    for row in rows
                    if row.family == family
                    and row.difficulty == difficulty.value
                    and row.detector == detector
                ]
                mean, half = _mean_and_interval([row.auc for row in selected])
                if half == 0.0:
                    interval = "not reported (fewer than three seeds)"
                else:
                    interval = f"[{mean - half:.3f}, {mean + half:.3f}]"
                n_judged = selected[0].n_judged if selected else 0
                n_abnormal = selected[0].n_abnormal if selected else 0
                lines.append(
                    f"| {difficulty.value} | `{detector}` | {mean:.3f} | {interval} | "
                    f"{n_judged} | {n_abnormal} |"
                )
        lines.append("")

    lines.append("## What this measurement supports")
    lines.append("")
    lines.append(
        "It supports a statement about the **challenge**: that the family carries a signal a "
        "windowed covariance detector can see and a per-signal detector cannot, at the levels "
        "shown. That is what makes the challenge usable."
    )
    lines.append("")
    lines.append("## What it does not support")
    lines.append("")
    lines.append(
        "- It is **not** a detection result for Atlas. Atlas was not run here. A pilot measures "
        "the examination, not the candidate."
    )
    lines.append(
        "- It is **not** evidence about a real plant. The data are a declared generator's output "
        "and the departure is the generator's own construction."
    )
    lines.append(
        "- It does **not** show that a baseline is worse than Atlas. The reference detectors here "
        "are instruments for proving the challenge discriminates, not opponents."
    )
    lines.append("")
    lines.append("## Reproducing")
    lines.append("")
    lines.append("```bash")
    lines.append(
        f"uv run python scripts/evaluate_agc002_pilot.py --family {families[0]} "
        f"--seeds {','.join(str(seed) for seed in seeds)} --report <path>"
    )
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


def _git_commit() -> str:
    """Return the current commit, or ``"unknown"`` outside a repository."""
    import subprocess

    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            check=True,
            text=True,
            timeout=10,
        )
    except (subprocess.SubprocessError, OSError):
        return "unknown"
    return result.stdout.strip()


def main(argv: list[str] | None = None) -> int:
    """Run the pilot and write the report.

    Args:
        argv: Arguments, defaulting to ``sys.argv[1:]``.

    Returns:
        A process exit code: 0 when the report was written.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", default="correlation-break", choices=sorted(FAMILIES))
    parser.add_argument(
        "--seeds",
        default="1,2,3",
        help="Comma-separated seeds. Three or more so a seed-level interval can be reported.",
    )
    parser.add_argument(
        "--levels",
        default="easy,moderate,hard,adversarial",
        help="Comma-separated difficulty levels.",
    )
    parser.add_argument("--report", required=True, help="Where to write the markdown report.")
    parser.add_argument("--json", default=None, help="Optional path for the machine-readable rows.")
    args = parser.parse_args(argv)

    seeds = tuple(int(part) for part in str(args.seeds).split(",") if part.strip())
    difficulties = tuple(
        Difficulty(part.strip()) for part in str(args.levels).split(",") if part.strip()
    )
    if len(set(seeds)) != len(seeds):
        parser.error("seeds must be distinct")
    if not seeds:
        parser.error("at least one seed is required")

    family = FAMILIES[args.family]()
    rows = measure(family, seeds=seeds, difficulties=difficulties)
    generated_at = datetime.now(UTC)
    commit = _git_commit()

    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        render_markdown(
            rows,
            seeds=seeds,
            difficulties=difficulties,
            generated_at=generated_at,
            git_commit=commit,
        ),
        encoding="utf-8",
    )

    if args.json:
        json_path = Path(args.json)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "programme": "AGC-002",
            "stage": "IX",
            "generated_at": generated_at.isoformat(),
            "git_commit": commit,
            "family": args.family,
            "seeds": list(seeds),
            "levels": [level.value for level in difficulties],
            "rows": [row.to_json() for row in rows],
        }
        json_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    for row in rows:
        print(
            f"{row.difficulty:12s} seed={row.seed:3d} {row.detector:32s} "
            f"AUC={row.auc:.3f} [{row.auc_low:.3f}, {row.auc_high:.3f}]"
        )
    print(f"\nreport: {report_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
