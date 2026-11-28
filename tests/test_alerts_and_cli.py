import io
import json
from types import SimpleNamespace

import pytest

from healthmon import checks, cli
from healthmon.alerts import exit_code, format_line, print_report, use_colour
from healthmon.checks import CRIT, OK, WARN, Result


def r(status, msg="m"):
    return Result("x", "x", status, msg)


def test_format_line_plain_and_coloured():
    assert format_line(r(WARN, "hot")) == "[WARN] hot"
    assert format_line(r(CRIT, "down"), colour=True).startswith("\033[31m[CRIT]")


def test_colour_only_on_a_terminal_without_no_color(monkeypatch):
    tty = SimpleNamespace(isatty=lambda: True)
    monkeypatch.delenv("NO_COLOR", raising=False)
    assert use_colour(tty) is True
    monkeypatch.setenv("NO_COLOR", "1")
    assert use_colour(tty) is False
    assert use_colour(io.StringIO()) is False


def test_report_summary_and_quiet_mode():
    out = io.StringIO()
    print_report([r(OK, "fine"), r(WARN, "warm"), r(CRIT, "down")], out)
    text = out.getvalue()
    assert "fine" in text and "1 critical, 1 warning out of 3 checks" in text
    quiet = io.StringIO()
    print_report([r(OK, "fine"), r(CRIT, "down")], quiet, quiet=True)
    assert "fine" not in quiet.getvalue() and "down" in quiet.getvalue()
    allok = io.StringIO()
    print_report([r(OK)], allok, quiet=True)
    assert allok.getvalue() == "All 1 checks OK\n"


def test_exit_codes():
    assert [exit_code([r(s)]) for s in (OK, WARN, CRIT)] == [0, 1, 2]
    assert exit_code([]) == 0


@pytest.fixture
def quiet_system(monkeypatch):
    monkeypatch.setattr(checks.psutil, "cpu_percent", lambda interval=None: 10.0)
    monkeypatch.setattr(checks.psutil, "virtual_memory", lambda: SimpleNamespace(percent=20.0))
    monkeypatch.setattr(checks.psutil, "disk_usage", lambda p: SimpleNamespace(percent=30.0))


def test_cli_ok_writes_both_logs(quiet_system, tmp_path, capsys):
    code = cli.main(["--json", str(tmp_path / "a.jsonl"), "--csv", str(tmp_path / "a.csv"), "--host-name", "box"])
    assert code == 0
    assert "All 3 checks OK" in capsys.readouterr().out
    rows = [json.loads(x) for x in (tmp_path / "a.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {row["host"] for row in rows} == {"box"} and len(rows) == 3
    assert (tmp_path / "a.csv").exists()


def test_cli_exit_code_two_when_a_port_is_down(quiet_system, tmp_path, closed_port, capsys):
    cfg = tmp_path / "c.yml"
    cfg.write_text(f"ports:\n  - port: {closed_port}\n    name: api\n", encoding="utf-8")
    assert cli.main(["-c", str(cfg), "--only", "port"]) == 2
    assert "api" in capsys.readouterr().out


def test_cli_only_filter_and_errors(quiet_system, capsys):
    assert cli.main(["--only", "memory"]) == 0
    assert "All 1 checks OK" in capsys.readouterr().out
    assert cli.main(["--only", "gpu"]) == 3
    assert "unknown check" in capsys.readouterr().err
    assert cli.main(["-c", "/no/such/file.yml"]) == 3
    assert cli.main(["--watch", "0.1"]) == 3


def test_cli_watch_repeats_until_interrupted(quiet_system, monkeypatch, capsys):
    calls = []

    def fake_sleep(seconds):
        calls.append(seconds)
        if len(calls) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(cli.time, "sleep", fake_sleep)
    assert cli.main(["--watch", "5", "-q"]) == 0
    assert calls == [5, 5]
    assert capsys.readouterr().out.count("All 3 checks OK") == 2


def test_parse_only():
    assert cli.parse_only(None) is None
    assert cli.parse_only("cpu, disk") == {"cpu", "disk"}


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert "healthmon 1." in capsys.readouterr().out
