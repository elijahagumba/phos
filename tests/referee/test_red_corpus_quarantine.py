"""The referee refuses to fit a corpus reserved for final scoring.

The six entry points that were built around HAI, BATADAL and SWaT raise before they open a
path. Sealed and validation corpora live in an encrypted image outside this repository, so the
only way one of them gets opened by accident is through a code path that still names it. These
tests keep that from happening: the refusal is the first statement, and no module in the
package names a reserved path at all.
"""

from __future__ import annotations

import ast
import inspect
import textwrap
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import pytest

from phos.eval import Dataset
from phos.referee.demo import batadal_detector, hai_detector, swat_detector
from phos.referee.detectors import (
    AtlasDetector,
    _build_batadal_code_law_detections,
    _build_batadal_flow_anomaly_detections,
    _build_hai_code_law_detections,
)
from phos.referee.quarantine import QUARANTINE_ADR, QuarantinedCorpusError

REPO = Path(__file__).resolve().parents[2]
REFEREE = REPO / "src" / "phos" / "referee"

#: Path prefixes a reserved corpus would be opened through. None of these may remain in the
#: referee package: a constant that names the file is still a way to open it.
FORBIDDEN_PATHS = (
    "data/hai/",
    "data/hai-21.03",
    "data/hai-22.04",
    "data/hai-23.05",
    "data/batadal/",
)


def _body_after_docstring(fn: Callable[..., Any]) -> list[ast.stmt]:
    """The function body, docstring skipped, taken from the source as it is shipped."""
    source = inspect.getsource(fn)
    # getsource keeps the indent of a method. dedent would also strip a docstring's
    # relative indent incorrectly for some shapes, so shift by the def line only.
    lines = source.splitlines()
    indent = len(lines[0]) - len(lines[0].lstrip())
    shifted = "\n".join(line[indent:] if line.startswith(" " * indent) else line for line in lines)
    tree = ast.parse(shifted)
    function = tree.body[0]
    assert isinstance(function, ast.FunctionDef)
    body = list(function.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    return body


class TestTheEntryPointsRefuseBeforeAPathOpens:
    @pytest.mark.parametrize(
        "call",
        [
            pytest.param(lambda: hai_detector(), id="hai"),
            pytest.param(lambda: batadal_detector(), id="batadal"),
            pytest.param(lambda: swat_detector(Path("data/swat/train.csv")), id="swat"),
            pytest.param(
                lambda: _build_batadal_code_law_detections(cast(Dataset, object())),
                id="batadal-code-law",
            ),
            pytest.param(
                lambda: _build_batadal_flow_anomaly_detections(cast(Dataset, object())),
                id="batadal-flow",
            ),
            pytest.param(
                lambda: _build_hai_code_law_detections(cast(Dataset, object())),
                id="hai-code-law",
            ),
        ],
    )
    def test_each_entry_point_raises_and_names_the_record(self, call: Callable[[], None]) -> None:
        with pytest.raises(QuarantinedCorpusError) as caught:
            call()
        assert QUARANTINE_ADR in str(caught.value)
        assert caught.value.corpus

    @pytest.mark.parametrize(
        "fn",
        [
            hai_detector,
            batadal_detector,
            swat_detector,
            _build_batadal_code_law_detections,
            _build_batadal_flow_anomaly_detections,
            _build_hai_code_law_detections,
        ],
    )
    def test_the_raise_is_the_first_act(self, fn: Callable[..., Any]) -> None:
        body = _body_after_docstring(fn)
        assert body, fn
        assert isinstance(body[0], ast.Raise), f"{fn} does work before it refuses"

    def test_the_run_path_does_not_call_the_quarantined_builders(self) -> None:
        banned = {
            "_build_batadal_code_law_detections",
            "_build_batadal_flow_anomaly_detections",
            "_build_hai_code_law_detections",
        }
        tree = ast.parse(textwrap.dedent(inspect.getsource(AtlasDetector.run)))
        called = {
            node.func.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        assert called.isdisjoint(banned)

    def test_the_package_does_not_name_a_reserved_corpus_path(self) -> None:
        offenders: list[str] = []
        for path in sorted(REFEREE.rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            for needle in FORBIDDEN_PATHS:
                if needle in text:
                    offenders.append(f"{path.relative_to(REPO)} names {needle}")
        assert offenders == []
