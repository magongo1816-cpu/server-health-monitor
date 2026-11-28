import csv
import json
from datetime import datetime, timedelta, timezone

from healthmon.checks import CRIT, OK, Result
from healthmon.logs import CSV_FIELDS, record, write_logs

WHEN = datetime(2026, 3, 1, 12, 0, 0, tzinfo=timezone.utc)
RESULTS = [Result("cpu", "cpu", OK, "CPU at 12.34%", 12.34), Result("port", "db", CRIT, "db is down: refused")]


def test_record_shape_and_utc_timestamp():
    local = WHEN.astimezone(timezone(timedelta(hours=2)))
    row = record(RESULTS[0], "web1", local)
    assert row == {
        "timestamp": "2026-03-01T12:00:00+00:00",
        "host": "web1",
        "check": "cpu",
        "target": "cpu",
        "status": "OK",
        "value": 12.3,
        "message": "CPU at 12.34%",
    }
    assert record(RESULTS[1], "web1", WHEN)["value"] is None


def test_json_lines_append(tmp_path):
    path = tmp_path / "logs" / "health.jsonl"
    assert write_logs(RESULTS, "web1", path, None, WHEN) == 2
    write_logs(RESULTS, "web1", path, None, WHEN)
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 4 and rows[1]["status"] == "CRIT"


def test_csv_header_written_once(tmp_path):
    path = tmp_path / "health.csv"
    write_logs(RESULTS, "web1", None, path, WHEN)
    write_logs(RESULTS, "web1", None, path, WHEN)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0].split(",") == CSV_FIELDS
    assert len(lines) == 5
    with path.open(encoding="utf-8", newline="") as fh:
        assert next(csv.DictReader(fh))["check"] == "cpu"


def test_csv_blocks_formula_injection(tmp_path):
    path = tmp_path / "h.csv"
    evil = [Result("url", '=HYPERLINK("http://x")', CRIT, "+cmd|' /C calc'!A0")]
    write_logs(evil, "h", None, path, WHEN)
    with path.open(encoding="utf-8", newline="") as fh:
        row = next(csv.DictReader(fh))
    assert row["target"].startswith("'=") and row["message"].startswith("'+")


def test_no_paths_means_nothing_written(tmp_path):
    assert write_logs(RESULTS, "h", None, None, WHEN) == 2
    assert list(tmp_path.iterdir()) == []
