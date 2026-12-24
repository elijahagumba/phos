"""Score three-way labels on caught practice-plant events.

Bootstrap uses seed 20261222 and 1000 resamples, as declared. CHECK never
refits a model: it applies the weights written on FIT.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

import numpy
from numpy.typing import NDArray

from phos.atlas.three_way import (
    CaughtEvent,
    RuleParams,
    baseline_label,
    label_rules,
    rule_evidence,
)

KINDS: Final = ("fault", "tampering", "routine")
BOOT: Final = 20261222
SLACK: Final = (0, 5, 15, 30, 60)
FREEZE: Final = (0.0, 0.02, 0.05, 0.10, 0.20)
TRAIN: Final = (0.0, 1e-6, 1e-4)
GAP: Final = (0.05, 0.10, 0.20, 0.40, 1.01)

_Float = NDArray[numpy.float64]


def events_of(caught: Sequence[Mapping[str, object]]) -> list[tuple[CaughtEvent, str]]:
    """Unpack scored caught events."""
    out: list[tuple[CaughtEvent, str]] = []
    for row in caught:
        event = row["event"]
        truth = row["truth"]
        if not isinstance(event, CaughtEvent) or not isinstance(truth, str):
            raise SystemExit("caught event missing")
        out.append((event, truth))
    return out


def score_labels(
    pairs: Sequence[tuple[CaughtEvent, str]],
    assigned: Sequence[str],
    *,
    interval: bool = True,
) -> dict[str, object]:
    """Accuracy, safety count and confusion. Interval is optional."""
    confusion = {truth: dict.fromkeys(KINDS, 0) for truth in KINDS}
    correct = 0
    safety = 0
    flags: list[int] = []
    for (_event, truth), label in zip(pairs, assigned, strict=True):
        confusion[truth][label] += 1
        hit = int(label == truth)
        correct += hit
        flags.append(hit)
        if truth == "tampering" and label in {"fault", "routine"}:
            safety += 1
    accuracy = (correct / len(pairs)) if pairs else 0.0
    low, high = _interval(flags) if interval else (accuracy, accuracy)
    return {
        "accuracy": accuracy,
        "low": low,
        "high": high,
        "n": len(pairs),
        "correct": correct,
        "safety": safety,
        "confusion": confusion,
    }


def _number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise SystemExit(f"expected a number, got {value!r}")
    return float(value)


def _count(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise SystemExit(f"expected an integer, got {value!r}")
    return value


def separated(left: Mapping[str, object], right: Mapping[str, object]) -> int:
    """1 when the two accuracy intervals do not overlap or touch."""
    left_low, left_high = _number(left["low"]), _number(left["high"])
    right_low, right_high = _number(right["low"]), _number(right["high"])
    overlap = not (left_high < right_low or right_high < left_low)
    return 0 if overlap else 1


def apply_rules(pairs: Sequence[tuple[CaughtEvent, str]], params: RuleParams) -> list[str]:
    """Rule labels for each caught event."""
    return [label_rules(event, params).kind for event, _truth in pairs]


def apply_baseline(pairs: Sequence[tuple[CaughtEvent, str]]) -> list[str]:
    """One-signal baseline labels."""
    return [baseline_label(event.members).kind for event, _truth in pairs]


def choose_rules(
    pairs: Sequence[tuple[CaughtEvent, str]],
) -> tuple[RuleParams, dict[str, object], int]:
    """Pick FIT rule thresholds. Safety first, then accuracy."""
    best: tuple[int, float, RuleParams] | None = None
    tried = 0
    for slack in SLACK:
        for freeze in FREEZE:
            for floor in TRAIN:
                for gap in GAP:
                    params = RuleParams(slack, freeze, floor, gap)
                    scored = score_labels(pairs, apply_rules(pairs, params), interval=False)
                    tried += 1
                    key = (-_count(scored["safety"]), _number(scored["accuracy"]))
                    if best is None or key > (-best[0], best[1]):
                        best = (_count(scored["safety"]), _number(scored["accuracy"]), params)
    if best is None:
        raise SystemExit("no FIT parameter set")
    params = best[2]
    return params, score_labels(pairs, apply_rules(pairs, params)), tried


def fit_model(
    pairs: Sequence[tuple[CaughtEvent, str]], params: RuleParams, path: Path
) -> dict[str, object]:
    """Train logistic regression or a depth-3 tree on FIT caught events."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.tree import DecisionTreeClassifier

    features = numpy.vstack([features_of(event, params) for event, _truth in pairs])
    labels = numpy.array([truth for _event, truth in pairs])
    candidates: list[tuple[str, object]] = [
        ("logistic", LogisticRegression(max_iter=400, random_state=BOOT)),
        ("tree3", DecisionTreeClassifier(max_depth=3, random_state=BOOT)),
    ]
    best: dict[str, object] | None = None
    for name, model in candidates:
        model.fit(features, labels)  # type: ignore[attr-defined]
        proba = model.predict_proba(features)  # type: ignore[attr-defined]
        classes = [str(item) for item in model.classes_]  # type: ignore[attr-defined]
        for threshold in (0.34, 0.50, 0.60, 0.70, 0.80, 0.85, 0.90, 0.95, 0.99):
            assigned = [_from_proba(row, classes, threshold) for row in proba]
            scored = score_labels(pairs, assigned, interval=False)
            record = {"model": name, "threshold": threshold, "score": scored}
            if best is None or _better(scored, best["score"]):  # type: ignore[arg-type]
                best = record
    if best is None:
        raise SystemExit("no FIT model")
    chosen: object = DecisionTreeClassifier(max_depth=3, random_state=BOOT)
    if best["model"] == "logistic":
        chosen = LogisticRegression(max_iter=400, random_state=BOOT)
    chosen.fit(features, labels)  # type: ignore[attr-defined]
    payload: dict[str, object] = {
        "path": "model",
        "model": best["model"],
        "threshold": best["threshold"],
        "classes": [str(item) for item in chosen.classes_],  # type: ignore[attr-defined]
        "score": score_labels(
            pairs,
            _assign_fitted(chosen, features, _number(best["threshold"])),
        ),
    }
    if best["model"] == "logistic":
        payload["coef"] = chosen.coef_.tolist()  # type: ignore[attr-defined]
        payload["intercept"] = chosen.intercept_.tolist()  # type: ignore[attr-defined]
    else:
        payload["tree"] = _tree_dump(chosen)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def predict_model(
    pairs: Sequence[tuple[CaughtEvent, str]],
    params: RuleParams,
    stored: Mapping[str, object],
    threshold: float,
) -> tuple[list[str], list[str]]:
    """Apply a FIT model to CHECK events. Does not refit."""
    features = numpy.vstack([features_of(event, params) for event, _truth in pairs])
    raw_classes = stored["classes"]
    if not isinstance(raw_classes, list):
        raise SystemExit("model classes missing")
    classes = [str(item) for item in raw_classes]
    if stored["model"] == "logistic":
        coef = numpy.asarray(stored["coef"], dtype=numpy.float64)
        intercept = numpy.asarray(stored["intercept"], dtype=numpy.float64)
        logits = features @ coef.T + intercept
        shifted = logits - logits.max(axis=1, keepdims=True)
        exp = numpy.exp(shifted)
        proba = exp / exp.sum(axis=1, keepdims=True)
    else:
        proba = _tree_proba(features, stored)
    assigned = [_from_proba(row, classes, threshold) for row in proba]
    sentences = [
        f"The model named {label} from member count, departing count, "
        "the rule flags and the schedule."
        for label in assigned
    ]
    return assigned, sentences


def features_of(event: CaughtEvent, params: RuleParams) -> _Float:
    """Features the rules may use. No true class."""
    return numpy.asarray(rule_evidence(event, params), dtype=numpy.float64)


def _interval(flags: Sequence[int]) -> tuple[float, float]:
    values = numpy.asarray(list(flags), dtype=numpy.float64)
    if values.size == 0:
        return 0.0, 0.0
    rng = numpy.random.default_rng(BOOT)
    sample = numpy.empty(1000, dtype=numpy.float64)
    for index in range(1000):
        sample[index] = float(rng.choice(values, size=values.size, replace=True).mean())
    low, high = numpy.quantile(sample, [0.025, 0.975])
    return float(low), float(high)


def _better(left: Mapping[str, object], right: Mapping[str, object]) -> bool:
    if _count(left["safety"]) != _count(right["safety"]):
        return _count(left["safety"]) < _count(right["safety"])
    return _number(left["accuracy"]) > _number(right["accuracy"])


def _from_proba(row: NDArray[numpy.float64], classes: Sequence[str], threshold: float) -> str:
    best_at = int(numpy.argmax(row))
    kind = classes[best_at]
    if kind in {"fault", "routine"} and float(row[best_at]) >= threshold:
        return kind
    return "tampering"


def _assign_fitted(model: object, features: _Float, threshold: float) -> list[str]:
    proba = model.predict_proba(features)  # type: ignore[attr-defined]
    classes = [str(item) for item in model.classes_]  # type: ignore[attr-defined]
    return [_from_proba(row, classes, threshold) for row in proba]


def _tree_dump(model: object) -> dict[str, object]:
    tree = model.tree_  # type: ignore[attr-defined]
    return {
        "feature": [int(item) for item in tree.feature],
        "threshold": [float(item) for item in tree.threshold],
        "left": [int(item) for item in tree.children_left],
        "right": [int(item) for item in tree.children_right],
        "value": tree.value.tolist(),
    }


def _tree_proba(features: _Float, stored: Mapping[str, object]) -> _Float:
    dump = stored["tree"]
    if not isinstance(dump, dict):
        raise SystemExit("tree dump missing")
    feature = [int(item) for item in dump["feature"]]
    threshold = [float(item) for item in dump["threshold"]]
    left = [int(item) for item in dump["left"]]
    right = [int(item) for item in dump["right"]]
    value = numpy.asarray(dump["value"], dtype=numpy.float64)
    width = value.shape[2] if value.ndim == 3 else value.shape[1]
    out = numpy.zeros((features.shape[0], width))
    for row_at, row in enumerate(features):
        node = 0
        while left[node] != right[node]:
            node = left[node] if row[feature[node]] <= threshold[node] else right[node]
        counts = value[node, 0] if value.ndim == 3 else value[node]
        total = float(counts.sum())
        out[row_at] = counts / total if total else counts
    return out
