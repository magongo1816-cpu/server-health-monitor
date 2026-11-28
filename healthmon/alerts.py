"""Console alerts. Colour is only used on a real terminal and never when NO_COLOR is set."""

from __future__ import annotations

import os
import sys
from typing import TextIO

from healthmon.checks import CRIT, OK, WARN, Result, worst

_COLOURS = {OK: "32", WARN: "33", CRIT: "31"}


def use_colour(stream: TextIO) -> bool:
    return stream.isatty() and "NO_COLOR" not in os.environ


def format_line(result: Result, colour: bool = False) -> str:
    tag = f"[{result.status:<4}]"
    if colour:
        tag = f"\033[{_COLOURS[result.status]}m{tag}\033[0m"
    return f"{tag} {result.message}"


def print_report(results: list[Result], stream: TextIO | None = None, quiet: bool = False) -> None:
    """Print every result, or only the problems with quiet=True, then a one-line summary."""
    stream = stream or sys.stdout
    colour = use_colour(stream)
    for r in results:
        if quiet and r.status == OK:
            continue
        print(format_line(r, colour), file=stream)
    problems = [r for r in results if r.status != OK]
    if problems:
        crit = sum(r.status == CRIT for r in results)
        warn = sum(r.status == WARN for r in results)
        print(f"{crit} critical, {warn} warning out of {len(results)} checks", file=stream)
    else:
        print(f"All {len(results)} checks OK", file=stream)


def exit_code(results: list[Result]) -> int:
    """Nagios style: 0 everything fine, 1 warnings, 2 critical."""
    return {OK: 0, WARN: 1, CRIT: 2}[worst(results)]
