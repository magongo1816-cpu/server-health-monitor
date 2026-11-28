"""Command line entry point: healthmon [--config FILE] [--json FILE] [--csv FILE] [--watch N]."""

from __future__ import annotations

import argparse
import socket
import sys
import time
from pathlib import Path

from healthmon import __version__
from healthmon.alerts import exit_code, print_report
from healthmon.checks import run_all
from healthmon.config import ConfigError, load_config
from healthmon.logs import write_logs

KINDS = ("cpu", "memory", "disk", "port", "url")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="healthmon", description="Check CPU, memory, disk, service ports and URLs.")
    p.add_argument("-c", "--config", help="YAML file with thresholds, ports and URLs")
    p.add_argument("--json", dest="json_path", type=Path, help="append results to this JSON Lines file")
    p.add_argument("--csv", dest="csv_path", type=Path, help="append results to this CSV file")
    p.add_argument("--only", help=f"comma separated subset of: {', '.join(KINDS)}")
    p.add_argument("-q", "--quiet", action="store_true", help="print only warnings and critical results")
    p.add_argument("-w", "--watch", type=float, metavar="SECONDS", help="repeat every N seconds until Ctrl+C")
    p.add_argument("--host-name", default=socket.gethostname(), help="name written into the logs")
    p.add_argument("--version", action="version", version=f"healthmon {__version__}")
    return p


def parse_only(text: str | None) -> set[str] | None:
    if not text:
        return None
    wanted = {part.strip() for part in text.split(",") if part.strip()}
    unknown = wanted - set(KINDS)
    if unknown:
        raise ConfigError(f"unknown check type(s): {', '.join(sorted(unknown))}")
    return wanted


def run_once(args, config, only) -> int:
    results = run_all(config, only)
    print_report(results, quiet=args.quiet)
    write_logs(results, args.host_name, args.json_path, args.csv_path)
    return exit_code(results)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = load_config(args.config)
        only = parse_only(args.only)
    except ConfigError as exc:
        print(f"healthmon: {exc}", file=sys.stderr)
        return 3
    if args.watch is None:
        return run_once(args, config, only)
    if args.watch < 1:
        print("healthmon: --watch must be at least 1 second", file=sys.stderr)
        return 3
    try:
        while True:
            run_once(args, config, only)
            time.sleep(args.watch)
    except KeyboardInterrupt:
        return 0
