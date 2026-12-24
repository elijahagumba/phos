"""The public pages state the alert limit the engine really uses.

The ceiling is ``ALERTS_PER_SHIFT`` in the frozen champion. This fails when a public page states a
different one. In the lab the pages are in the overlay; in the public repository they are at the
root.
"""

import re
from pathlib import Path
from typing import Final

import pytest

from phos.atlas.consistency import ALERTS_PER_SHIFT

_ROOT: Final = Path(__file__).resolve().parents[2]
_OVERLAY: Final = _ROOT / "public" / "overlay"
_PAGES: Final = _OVERLAY if _OVERLAY.is_dir() else _ROOT
_WORDS: Final = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
_CEILING: Final = re.compile(rf"\b(\d+|{'|'.join(_WORDS)})\s+alerts?\s+a\s+shift\b", re.IGNORECASE)


def _as_int(value: str) -> int:
    return int(value) if value.isdigit() else _WORDS.index(value.casefold()) + 1


@pytest.mark.parametrize("page", ["README.md", "TECHNICAL.md"])
def test_every_ceiling_a_page_states_is_the_code_ceiling(page: str) -> None:
    text = (_PAGES / page).read_text(encoding="utf-8")
    assert {_as_int(found) for found in _CEILING.findall(text)} == {ALERTS_PER_SHIFT}


@pytest.mark.parametrize("page", ["README.md", "TECHNICAL.md"])
def test_every_picture_and_local_link_on_a_page_exists(page: str) -> None:
    if _PAGES != _ROOT:
        pytest.skip("the page's links resolve in the public tree, not in the lab")
    text = re.sub(r"```.*?```", "", (_ROOT / page).read_text(encoding="utf-8"), flags=re.DOTALL)
    targets = re.findall(r"\]\(([^)#\s]+)", text) + re.findall(r'src="([^"]+)"', text)
    local = [target for target in targets if not re.match(r"[a-z]+:", target)]
    assert local
    assert [target for target in local if not (_ROOT / target).exists()] == []
