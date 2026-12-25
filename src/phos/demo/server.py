"""Serve the live demo's screen to a browser on this machine, and nowhere else.

The page asks for new samples a few times a second and sends back what the person pressed. The
server listens on the loopback address only, answers only requests addressed to it by that name, and
serves only the files beside it. Nothing is fetched from, or sent to, anywhere.
"""

from __future__ import annotations

import json
import threading
import time
import webbrowser
from collections import deque
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from typing import Any, Final
from urllib.parse import parse_qs, urlparse

from phos.demo.live import STEP, LivePlant, Row

__all__ = ["Screen", "serve", "start"]

_SAMPLES_A_SECOND: Final = 6.0
"""Six ten-second samples a second: one second on the screen is one minute in the plant."""
_KEPT: Final = 240
_FILES: Final = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/screen.js": ("screen.js", "text/javascript; charset=utf-8"),
    "/PhosDisplay-Regular.woff2": ("PhosDisplay-Regular.woff2", "font/woff2"),
    "/PhosDisplay-Medium.woff2": ("PhosDisplay-Medium.woff2", "font/woff2"),
}


class Screen:
    """The plant on a clock, and the last few minutes of it for the page to draw."""

    def __init__(self, plant: LivePlant) -> None:
        """Fill the screen with ordinary running so the page opens on a full chart."""
        self._plant = plant
        self._lock = threading.Lock()
        self._rows: deque[tuple[int, Row]] = deque(maxlen=_KEPT)
        self._saved: list[tuple[int, Row]] = []
        self._count = 0
        for _ in range(_KEPT):
            self.tick()

    def tick(self) -> None:
        """Take one sample."""
        with self._lock:
            self._rows.append((self._count, self._plant.tick()))
            self._count += 1

    def act(self, what: str, gauge: int | None) -> None:
        """Do what the person pressed: ``change``, ``fail`` or ``restore``."""
        with self._lock:
            if self._saved:
                self._rows = deque(self._saved, maxlen=_KEPT)
                self._saved = []
            if what == "change":
                self._plant.change(gauge)
            elif what == "fail":
                self._plant.fail()
            elif what == "restore":
                self._plant.restore()
                return
            else:
                raise ValueError(f"unknown action {what!r}")
            self._saved = list(self._rows)

    def gauges(self) -> list[dict[str, str | float]]:
        """Return each gauge's name, its unit, and how much it moves on an ordinary day."""
        spread = self._plant.spread
        return [
            {"name": s.label, "unit": s.unit, "spread": spread[i] * 4}
            for i, s in enumerate(self._plant.signals)
        ]

    def state(self, epoch: int, since: int) -> dict[str, Any]:
        """Return the samples after ``since``, or all of them if time was wound back."""
        with self._lock:
            now, plant = self._plant.attempt, self._plant
            fresh = epoch != plant.epoch
            return {
                "epoch": plant.epoch,
                "fresh": fresh,
                "rows": [
                    [n, r.says, r.real, r.expects] for n, r in self._rows if fresh or n > since
                ],
                "kind": now.kind,
                "gauge": now.gauge,
                "named": now.named,
                "outcome": now.outcome,
                "minutes": now.age * STEP.total_seconds() / 60,
                "found_after": None
                if now.alarm_age is None
                else now.alarm_age * STEP.total_seconds() / 60,
                "moved": abs(now.moved(now.alarm_age or now.age)),
                "tally": dict(plant.tally),
            }


def _handler(screen: Screen) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: object) -> None:
            """Keep the terminal quiet."""

        def _send(self, status: HTTPStatus, kind: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, value: object) -> None:
            body = json.dumps(value, allow_nan=False).encode()
            self._send(HTTPStatus.OK, "application/json", body)

        def _refuse(self, status: HTTPStatus) -> None:
            self._send(status, "text/plain", status.phrase.encode())

        def _is_local(self) -> bool:
            """Refuse a page elsewhere that has pointed its own name at this machine."""
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            return host in {"127.0.0.1", "localhost"}

        def do_GET(self) -> None:
            url = urlparse(self.path)
            if not self._is_local():
                self._refuse(HTTPStatus.FORBIDDEN)
            elif url.path == "/gauges":
                self._json(screen.gauges())
            elif url.path == "/state":
                query = parse_qs(url.query)
                try:
                    epoch, since = int(query["epoch"][0]), int(query["since"][0])
                except (KeyError, ValueError):
                    self._refuse(HTTPStatus.BAD_REQUEST)
                    return
                self._json(screen.state(epoch, since))
            elif url.path in _FILES:
                name, kind = _FILES[url.path]
                body = (files("phos.demo") / "screen" / name).read_bytes()
                self._send(HTTPStatus.OK, kind, body)
            else:
                self._refuse(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            # Another site cannot send this content type here without asking first, and is told no.
            if not self._is_local() or self.headers.get("Content-Type") != "application/json":
                self._refuse(HTTPStatus.FORBIDDEN)
                return
            try:
                length = min(int(self.headers.get("Content-Length") or 0), 1000)
                asked = json.loads(self.rfile.read(length))
                gauge = asked.get("gauge")
                screen.act(str(asked["do"]), None if gauge is None else int(gauge))
            except (AttributeError, KeyError, TypeError, ValueError):
                self._refuse(HTTPStatus.BAD_REQUEST)
                return
            self._json({"ok": True})

    return Handler


def start(screen: Screen, port: int = 0) -> ThreadingHTTPServer:
    """Start answering on the loopback address and return the server. Port 0 picks a free one."""
    server = ThreadingHTTPServer(("127.0.0.1", port), _handler(screen))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def serve(seed: int, port: int = 0, open_browser: bool = True) -> int:
    """Run the live demo until the person presses Ctrl and C."""
    print("\n  Phos. Atlas is learning two ordinary days of a simulated power station.", flush=True)
    screen = Screen(LivePlant(seed))
    server = start(screen, port)
    address = f"http://127.0.0.1:{server.server_port}"
    print(f"  Ready. Open {address}")
    print("  Press a gauge to change what it says. Ctrl+C here to stop.\n", flush=True)
    if open_browser:
        webbrowser.open(address)
    due = time.monotonic()
    try:
        while True:
            screen.tick()
            due = max(due + 1 / _SAMPLES_A_SECOND, time.monotonic() - 1)
            time.sleep(max(0.0, due - time.monotonic()))
    except KeyboardInterrupt:
        print("  Stopped.")
    finally:
        server.shutdown()
        server.server_close()
    return 0
