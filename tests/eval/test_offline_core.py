"""Pin that the research core stays offline (Constitution §3.8).

This is not a product security audit. It is a source-shape check on **the detection core**: the
packages that compute a detection, a score, an alert or a narrative must not grow a network client,
a web surface, or a dependency on one. A detector whose result depends on a download is neither
reproducible nor defensible.

The original form of this test scanned every file under ``src/phos`` for the substring
``urllib.request`` and ``.connect(``. That caught the real thing and also a false positive:
``sqlite3.connect`` in a local database module. A substring is not a boundary, so the boundary is
stated as what it actually is: every package that answers "is this plant behaving normally" is
listed in :data:`CORE_PACKAGES`, and none of them may contain a network client.

A green result is not live-site readiness.
"""

from __future__ import annotations

import re
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CORE = _REPO_ROOT / "src" / "phos"

#: The packages that compute a detection, a score, an alert, a narrative or a calibration. These
#: are the "core" §3.8 names, listed explicitly so adding a package to the product is a deliberate
#: act rather than an accident of directory layout.
CORE_PACKAGES: tuple[str, ...] = (
    "atlas",
    "sentiel",
    "reasoning",
    "ontology",
    "models",
    "eval",
    "library",
    "breaking",
    "breaker",
    "referee",
    "forge",
    "genesis",
    "guards",
    "runrecord",
    "viewer",
    "synth",
    "release",
    "demo",
)

# Substrings that mean a network client or a product HTTP surface, not address formatting. Applied
# to the core packages, where a local database's ``.connect(`` is reported separately below rather
# than conflated with it.
_FORBIDDEN_SUBSTRINGS: tuple[str, ...] = (
    "socket.socket",
    "socket.create_connection",
    "httpx",
    "fastapi",
    "uvicorn",
    "urllib.request",
    "urllib3",
    "aiohttp",
)

#: A bare ``.connect(`` is a network client *except* on a database connection, which is local I/O
#: and is what ``sqlite3`` is for. The distinction is stated rather than ignored.
_DB_CONNECT = re.compile(r"(?:sqlite3|dbapi)\w*\.connect\(")

#: The store's own handle, ``with self.connect() as connection`` or ``store.connect()``. This is a
#: local SQLite connection and is named so a reader can see what the exemption covers.
_LOCAL_HANDLE_CONNECT = re.compile(r"(?:self|store|corpus|db|connection)\.connect\(")

_REQUESTS_IMPORT = re.compile(r"(?m)^\s*(?:import\s+requests\b|from\s+requests\b)")
_REQUESTS_ATTR = re.compile(r"\brequests\.")

_ABSENT_TREES: tuple[str, ...] = (
    "src/phos/api",
    "src/phos/intelligence",
    "ui",
)


def _core_python_files() -> list[Path]:
    """Return every ``.py`` file under ``src/phos``, in a stable order."""
    return sorted(path for path in _CORE.rglob("*.py") if path.is_file())


def _package_of(path: Path) -> str:
    """Return the top-level package name a file under ``src/phos`` belongs to."""
    relative = path.relative_to(_CORE).as_posix()
    return relative.split("/", 1)[0] if "/" in relative else ""


def _is_core(path: Path) -> bool:
    """Return whether ``path`` is part of a core package."""
    return _package_of(path) in CORE_PACKAGES


def _requests_as_network_client(source: str) -> bool:
    """Return True when ``requests`` is imported or used as an HTTP client."""
    return _REQUESTS_IMPORT.search(source) is not None or _REQUESTS_ATTR.search(source) is not None


def _forbidden_hits(source: str, *, allow_local_connect: bool = False) -> list[str]:
    """Return the forbidden tokens present in ``source``, ignoring local database connections.

    Args:
        source: The file's text.
        allow_local_connect: Whether a bare ``.connect(`` is acceptable. It is *not* for a module
            that performs network I/O; it *is* for a module whose connection is the corpus's own
            SQLite handle, which is local I/O and is what the store is for. The distinction is
            passed in rather than guessed at, because guessing is how a real client would slip
            through next to four database handles.
    """
    without_db = _DB_CONNECT.sub("", source)
    hits = [token for token in _FORBIDDEN_SUBSTRINGS if token in without_db]
    if not allow_local_connect and _LOCAL_HANDLE_CONNECT.search(without_db):
        hits.append(".connect(")
    if _requests_as_network_client(source):
        hits.append("requests.")
    return hits


def test_the_core_packages_contain_no_network_clients() -> None:
    """Each detection core package is offline. This is the §3.8 property."""
    files = [path for path in _core_python_files() if _is_core(path)]
    assert files, "the core packages must contain Python files to scan"

    offenders: list[str] = []
    for path in files:
        hits = _forbidden_hits(path.read_text(encoding="utf-8"))
        if hits:
            relative = path.relative_to(_REPO_ROOT).as_posix()
            offenders.append(f"{relative}: {', '.join(hits)}")

    assert offenders == [], (
        "Constitution §3.8: the detection core is pure and offline; these files look like a "
        "network client: " + "; ".join(offenders)
    )


def test_import_socket_is_allowed_only_for_address_formatting() -> None:
    capture = _CORE / "atlas" / "packet" / "capture.py"
    text = capture.read_text(encoding="utf-8")
    assert "import socket" in text
    assert "socket.inet_ntop" in text
    assert "socket.AF_INET" in text
    assert "socket.socket" not in text
    assert "socket.create_connection" not in text


def test_product_surface_trees_are_absent() -> None:
    present = [relative for relative in _ABSENT_TREES if (_REPO_ROOT / relative).exists()]
    assert present == [], (
        "Constitution §3.8: api, intelligence, and ui must not exist as code trees; found "
        + ", ".join(present)
    )
