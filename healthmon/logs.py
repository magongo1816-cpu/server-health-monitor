"""Write results to JSON Lines and CSV files, one row per check per run."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from healthmon.checks import Result

CSV_FIELDS = ["timestamp", "host", "check", "target", "status", "value", "message"]
_FORMULA_START = ("=", "+", "-", "@")


def record(result: Result, host: str, when: datetime) -> dict:
    return {
        "timestamp": when.astimezone(timezone.utc).isoformat(timespec="seconds"),
        "host": host,
        "check": result.check,
        "target": result.target,
        "status": result.status,
        "value": None if result.value is None else round(result.value, 1),
        "message": result.message,
    }


def _safe_cell(value):
    """Stop a spreadsheet from running a URL or message as a formula."""
    if isinstance(value, str) and value.startswith(_FORMULA_START):
        return "'" + value
    return value


def append_json(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def append_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists() or path.stat().st_size == 0
    with path.open("a", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        if new_file:
            writer.writeheader()
        for row in rows:
            writer.writerow({k: _safe_cell(v) for k, v in row.items()})


def write_logs(
    results: list[Result], host: str, json_path: Path | None, csv_path: Path | None, when: datetime | None = None
) -> int:
    when = when or datetime.now(timezone.utc)
    rows = [record(r, host, when) for r in results]
    if json_path:
        append_json(json_path, rows)
    if csv_path:
        append_csv(csv_path, rows)
    return len(rows)
