"""Every value in the public tables is the value its record holds (ADR 0381).

``chart_records`` reads the committed records with the standard library only, so this runs
everywhere, including the public repository, where the overlay lands at the root. Whole table rows
are compared, so a number elsewhere on the page cannot satisfy an assertion.
"""

from pathlib import Path
from typing import Final

from public.figures.chart_records import a2_rows, lane3_dial, lane4_knots

_ROOT: Final = Path(__file__).resolve().parents[2]
_OVERLAY: Final = _ROOT / "public" / "overlay" / "TECHNICAL.md"
_PAGE: Final = _OVERLAY if _OVERLAY.is_file() else _ROOT / "TECHNICAL.md"


def _rows() -> set[str]:
    return set(_PAGE.read_text(encoding="utf-8").splitlines())


def test_the_test_rig_table_holds_the_a2_record() -> None:
    for row in a2_rows():
        name = row.corpus.replace("hai-", "HAI ")
        line = (
            f"| {name} | {row.caught} of {row.attacks} | {row.opponent_caught} of {row.attacks} |"
        )
        assert line in _rows()


def test_the_running_tally_table_holds_the_lane3_record() -> None:
    dial = lane3_dial()
    assert f"| Setting | Caught, of {dial.attacks} | Typical delay |" in _rows()
    assert f"| The engine | {dial.frozen_caught} | {dial.frozen_delay_seconds} s |" in _rows()
    for setting in dial.settings:
        assert f"| {setting.cap:.2f} | {setting.caught} | {setting.delay_seconds} s |" in _rows()


def test_the_bending_model_table_holds_the_lane4_record() -> None:
    table = lane4_knots()
    assert f"| Knots | Caught, of {table.attacks} | False alarms a day |" in _rows()
    for setting in table.settings:
        name = "0, the engine" if setting.knots == 0 else str(setting.knots)
        assert f"| {name} | {setting.caught} | {setting.false_alarms_per_day:.2f} |" in _rows()
