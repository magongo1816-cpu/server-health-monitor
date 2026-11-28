"""The checks. Each returns a Result and never raises: a failure is a CRITICAL result."""

from __future__ import annotations

import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

import psutil

from healthmon.config import Config, PortCheck, Thresholds, UrlCheck

OK, WARN, CRIT = "OK", "WARN", "CRIT"
_ORDER = {OK: 0, WARN: 1, CRIT: 2}


@dataclass(frozen=True)
class Result:
    check: str  # cpu, memory, disk, port, url
    target: str
    status: str
    message: str
    value: float | None = None  # percent used, or milliseconds for a url


def level(value: float, warn: float, crit: float) -> str:
    """Percent used against thresholds. The boundary counts: exactly warn is WARN."""
    if value >= crit:
        return CRIT
    return WARN if value >= warn else OK


def worst(results: list[Result]) -> str:
    return max((r.status for r in results), key=_ORDER.__getitem__, default=OK)


def check_cpu(t: Thresholds, sample_seconds: float = 1.0) -> Result:
    value = psutil.cpu_percent(interval=sample_seconds or None)
    status = level(value, t.cpu_warn, t.cpu_crit)
    return Result("cpu", "cpu", status, f"CPU at {value:.1f}%", value)


def check_memory(t: Thresholds) -> Result:
    value = psutil.virtual_memory().percent
    status = level(value, t.memory_warn, t.memory_crit)
    return Result("memory", "memory", status, f"Memory at {value:.1f}%", value)


def check_disk(t: Thresholds, path: str) -> Result:
    try:
        value = psutil.disk_usage(path).percent
    except OSError as exc:
        return Result("disk", path, CRIT, f"Cannot read disk usage for {path}: {exc.strerror}")
    status = level(value, t.disk_warn, t.disk_crit)
    return Result("disk", path, status, f"Disk {path} at {value:.1f}%", value)


def check_port(p: PortCheck) -> Result:
    start = time.perf_counter()
    try:
        with socket.create_connection((p.host, p.port), timeout=p.timeout):
            pass
    except OSError as exc:
        reason = "timed out" if isinstance(exc, TimeoutError) else (exc.strerror or "refused")
        return Result("port", p.label, CRIT, f"{p.label} ({p.host}:{p.port}) is down: {reason}")
    ms = (time.perf_counter() - start) * 1000
    return Result("port", p.label, OK, f"{p.label} accepts connections ({ms:.0f} ms)", ms)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # report the redirect itself instead of following it
        return None


def check_url(u: UrlCheck) -> Result:
    request = urllib.request.Request(u.url, headers={"User-Agent": "server-health-monitor/1.0"})  # noqa: S310
    opener = urllib.request.build_opener(_NoRedirect)
    start = time.perf_counter()
    try:
        with opener.open(request, timeout=u.timeout) as response:  # noqa: S310
            status_code = response.status
    except urllib.error.HTTPError as exc:
        status_code = exc.code
    except (urllib.error.URLError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return Result("url", u.label, CRIT, f"{u.label} is unreachable: {reason}")
    ms = (time.perf_counter() - start) * 1000
    if status_code != u.expect_status:
        return Result("url", u.label, CRIT, f"{u.label} returned {status_code}, expected {u.expect_status}", ms)
    if ms > u.slow_ms:
        return Result("url", u.label, WARN, f"{u.label} is slow: {ms:.0f} ms (limit {u.slow_ms:.0f})", ms)
    return Result("url", u.label, OK, f"{u.label} returned {status_code} in {ms:.0f} ms", ms)


def run_all(config: Config, only: set[str] | None = None) -> list[Result]:
    """Run every configured check. `only` limits it to some of: cpu, memory, disk, port, url."""

    def wanted(name: str) -> bool:
        return only is None or name in only

    results: list[Result] = []
    if wanted("cpu"):
        results.append(check_cpu(config.thresholds, config.cpu_sample_seconds))
    if wanted("memory"):
        results.append(check_memory(config.thresholds))
    if wanted("disk"):
        results.extend(check_disk(config.thresholds, p) for p in config.disk_paths)
    if wanted("port"):
        results.extend(check_port(p) for p in config.ports)
    if wanted("url"):
        results.extend(check_url(u) for u in config.urls)
    return results
