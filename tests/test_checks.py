from types import SimpleNamespace

import pytest

from healthmon import checks
from healthmon.checks import CRIT, OK, WARN, Result, level, worst
from healthmon.config import Config, PortCheck, Thresholds, UrlCheck

T = Thresholds(cpu_warn=70, cpu_crit=90, memory_warn=60, memory_crit=85, disk_warn=50, disk_crit=80)


@pytest.mark.parametrize(
    ("value", "expected"), [(0, OK), (69.9, OK), (70, WARN), (89.9, WARN), (90, CRIT), (100, CRIT)]
)
def test_level_boundaries(value, expected):
    assert level(value, 70, 90) == expected


def test_worst_picks_the_most_serious():
    r = lambda s: Result("x", "x", s, "m")  # noqa: E731
    assert worst([]) == OK
    assert worst([r(OK), r(WARN)]) == WARN
    assert worst([r(WARN), r(CRIT), r(OK)]) == CRIT


def test_cpu_uses_psutil(monkeypatch):
    monkeypatch.setattr(checks.psutil, "cpu_percent", lambda interval=None: 75.0)
    result = checks.check_cpu(T, 0)
    assert (result.status, result.value) == (WARN, 75.0)
    assert "75.0%" in result.message


def test_memory_uses_psutil(monkeypatch):
    monkeypatch.setattr(checks.psutil, "virtual_memory", lambda: SimpleNamespace(percent=90.0))
    assert checks.check_memory(T).status == CRIT


def test_disk_levels_and_unreadable_path(monkeypatch):
    monkeypatch.setattr(checks.psutil, "disk_usage", lambda p: SimpleNamespace(percent=55.0))
    assert checks.check_disk(T, "/data").status == WARN

    def boom(path):
        raise FileNotFoundError(2, "No such file or directory")

    monkeypatch.setattr(checks.psutil, "disk_usage", boom)
    result = checks.check_disk(T, "/nope")
    assert result.status == CRIT
    assert "/nope" in result.message


def test_port_open_and_closed(server, closed_port):
    _, port = server
    assert checks.check_port(PortCheck("127.0.0.1", port, "web")).status == OK
    down = checks.check_port(PortCheck("127.0.0.1", closed_port, "api"))
    assert down.status == CRIT
    assert "api" in down.message


def test_port_label_defaults_to_host_and_port():
    assert PortCheck("db.local", 5432).label == "db.local:5432"


def test_url_ok_wrong_status_and_unreachable(server, closed_port):
    base, _ = server
    assert checks.check_url(UrlCheck(base + "/ok")).status == OK
    broken = checks.check_url(UrlCheck(base + "/broken"))
    assert broken.status == CRIT and "500" in broken.message
    assert checks.check_url(UrlCheck(base + "/broken", expect_status=500)).status == OK
    down = checks.check_url(UrlCheck(f"http://127.0.0.1:{closed_port}/", timeout=1))
    assert down.status == CRIT and "unreachable" in down.message


def test_url_slow_is_a_warning(server):
    base, _ = server
    result = checks.check_url(UrlCheck(base + "/slow", slow_ms=50))
    assert result.status == WARN and "slow" in result.message


def test_url_redirect_is_reported_not_followed(server):
    base, _ = server
    result = checks.check_url(UrlCheck(base + "/redirect"))
    assert result.status == CRIT and "302" in result.message
    assert checks.check_url(UrlCheck(base + "/redirect", expect_status=302)).status == OK


def test_run_all_respects_only(monkeypatch, server):
    base, port = server
    monkeypatch.setattr(checks.psutil, "cpu_percent", lambda interval=None: 1.0)
    monkeypatch.setattr(checks.psutil, "virtual_memory", lambda: SimpleNamespace(percent=1.0))
    monkeypatch.setattr(checks.psutil, "disk_usage", lambda p: SimpleNamespace(percent=1.0))
    cfg = Config(
        disk_paths=("/", "/data"),
        ports=(PortCheck("127.0.0.1", port),),
        urls=(UrlCheck(base + "/ok"),),
        cpu_sample_seconds=0,
    )
    assert [r.check for r in checks.run_all(cfg)] == ["cpu", "memory", "disk", "disk", "port", "url"]
    assert [r.check for r in checks.run_all(cfg, {"port", "url"})] == ["port", "url"]


def test_real_system_checks_return_a_percentage():
    for result in (checks.check_cpu(T, 0.1), checks.check_memory(T), checks.check_disk(T, "/")):
        assert 0 <= result.value <= 100
