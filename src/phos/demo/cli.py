"""The ``phos`` command: ``phos demo`` and ``phos onboard`` (ADR 0341)."""

from __future__ import annotations

import argparse
import os
import random
import sys
from collections.abc import Sequence

from phos.atlas.onboarding import ONBOARD_SUMMARY, build_parser
from phos.atlas.onboarding import main as onboard_main
from phos.demo.pipeline import PLANT, Scenario, Stage, run_demo
from phos.demo.render import Style, render_header, render_result, render_stage

__all__ = ["main"]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="phos",
        description="PHOS: behavioural security that tells you what it doesn't know.",
    )
    commands = parser.add_subparsers(dest="command", metavar="command")
    demo = commands.add_parser(
        "demo",
        help="open a live simulated power station and try to fool Atlas",
        description=(
            "Open a simulated power station in your browser, watched live by Atlas. Press a gauge "
            "to change what it says, and see whether Atlas notices. Everything runs on this "
            "machine. With --text or --scenario, print one simulated incident at a water works "
            "in the terminal instead. A demonstration, not a measurement."
        ),
    )
    demo.add_argument(
        "--scenario",
        choices=[scenario.value for scenario in Scenario],
        help="print one incident instead of opening the live screen",
    )
    demo.add_argument("--text", action="store_true", help="the same as --scenario unauthorised")
    demo.add_argument("--seed", type=int, help="repeat a run (default: 11 in text, random live)")
    demo.add_argument("--port", type=int, default=0, help="port for the live screen (default: any)")
    demo.add_argument("--no-browser", action="store_true", help="print the address, open nothing")
    demo.add_argument("--no-colour", action="store_true", help="plain text, no ANSI styling")
    build_parser(
        commands.add_parser(
            "onboard",
            help="read a historian export and propose a role and a kind for each tag",
            description=(
                ONBOARD_SUMMARY + " Reads local files only: it makes no network calls, starts no "
                "agents, and nothing leaves your machine. A capture is optional; a historian "
                "export on its own produces a brief."
            ),
        )
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the ``phos`` command line."""
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "onboard":
        return onboard_main(_onboard_argv(argv))
    if args.command != "demo":
        parser.print_help()
        return 0

    if not args.text and args.scenario is None:
        # Imported here so the rest of the command stays quick to start.
        from phos.demo.server import serve

        seed = random.SystemRandom().randrange(1000, 100_000) if args.seed is None else args.seed
        return serve(seed, port=args.port, open_browser=not args.no_browser)

    seed = 11 if args.seed is None else args.seed
    colour = not args.no_colour and "NO_COLOR" not in os.environ and sys.stdout.isatty()
    style = Style(colour=colour)
    label = "simulated " + PLANT.replace("-", " ") + " plant"

    def show(stage: Stage) -> None:
        print(render_stage(stage, style), flush=True)

    print(render_header(label, seed, style), flush=True)
    result = run_demo(Scenario(args.scenario or Scenario.UNAUTHORISED), seed=seed, on_stage=show)
    print(render_result(result, style), flush=True)
    return 0


def _onboard_argv(argv: Sequence[str] | None) -> list[str]:
    """Return the arguments after ``onboard``, for `phos.atlas.onboarding.main`.

    The subcommand's own parser has already accepted them, so re-parsing is a formality that keeps
    one implementation of the brief rather than two (ADR 0341).

    Args:
        argv: What `main` was given, or ``None`` to read ``sys.argv``.

    Returns:
        Every argument following the ``onboard`` word.
    """
    words = list(sys.argv[1:] if argv is None else argv)
    return words[words.index("onboard") + 1 :]


if __name__ == "__main__":
    raise SystemExit(main())
