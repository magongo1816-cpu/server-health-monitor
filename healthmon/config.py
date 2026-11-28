"""Configuration: a YAML file with thresholds, ports and URLs. Every key is optional."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


class ConfigError(ValueError):
    """The config file is missing, unreadable or has a bad value."""


@dataclass(frozen=True)
class Thresholds:
    cpu_warn: float = 80.0
    cpu_crit: float = 95.0
    memory_warn: float = 80.0
    memory_crit: float = 95.0
    disk_warn: float = 80.0
    disk_crit: float = 95.0


@dataclass(frozen=True)
class PortCheck:
    host: str
    port: int
    name: str = ""
    timeout: float = 3.0

    @property
    def label(self) -> str:
        return self.name or f"{self.host}:{self.port}"


@dataclass(frozen=True)
class UrlCheck:
    url: str
    name: str = ""
    expect_status: int = 200
    timeout: float = 5.0
    slow_ms: float = 2000.0

    @property
    def label(self) -> str:
        return self.name or self.url


@dataclass(frozen=True)
class Config:
    thresholds: Thresholds = field(default_factory=Thresholds)
    disk_paths: tuple[str, ...] = ("/",)
    ports: tuple[PortCheck, ...] = ()
    urls: tuple[UrlCheck, ...] = ()
    cpu_sample_seconds: float = 1.0


def _number(value, where: str, low: float = 0.0, high: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{where} must be a number")
    if value < low or (high is not None and value > high):
        raise ConfigError(f"{where} must be between {low} and {high if high is not None else 'infinity'}")
    return float(value)


def _thresholds(raw: dict) -> Thresholds:
    values = {}
    for key in Thresholds.__dataclass_fields__:
        if key in raw:
            values[key] = _number(raw[key], f"thresholds.{key}", 0, 100)
    result = Thresholds(**values)
    for metric in ("cpu", "memory", "disk"):
        if getattr(result, f"{metric}_warn") > getattr(result, f"{metric}_crit"):
            raise ConfigError(f"thresholds.{metric}_warn must not be above {metric}_crit")
    return result


def _ports(raw: list) -> tuple[PortCheck, ...]:
    out = []
    for i, item in enumerate(raw):
        where = f"ports[{i}]"
        if not isinstance(item, dict) or "port" not in item:
            raise ConfigError(f"{where} needs a port")
        port = int(_number(item["port"], f"{where}.port", 1, 65535))
        out.append(
            PortCheck(
                str(item.get("host", "127.0.0.1")),
                port,
                str(item.get("name", "")),
                _number(item.get("timeout", 3), f"{where}.timeout", 0.1, 120),
            )
        )
    return tuple(out)


def _urls(raw: list) -> tuple[UrlCheck, ...]:
    out = []
    for i, item in enumerate(raw):
        where = f"urls[{i}]"
        if isinstance(item, str):
            item = {"url": item}
        if not isinstance(item, dict) or "url" not in item:
            raise ConfigError(f"{where} needs a url")
        url = str(item["url"])
        if not url.startswith(("http://", "https://")):
            raise ConfigError(f"{where}.url must start with http:// or https://")
        out.append(
            UrlCheck(
                url,
                str(item.get("name", "")),
                int(_number(item.get("expect_status", 200), f"{where}.expect_status", 100, 599)),
                _number(item.get("timeout", 5), f"{where}.timeout", 0.1, 120),
                _number(item.get("slow_ms", 2000), f"{where}.slow_ms", 1),
            )
        )
    return tuple(out)


def parse_config(raw: object) -> Config:
    if raw is None:
        return Config()
    if not isinstance(raw, dict):
        raise ConfigError("the config file must contain a mapping at the top level")
    disk = raw.get("disk_paths", ["/"])
    if not isinstance(disk, list) or not all(isinstance(p, str) for p in disk) or not disk:
        raise ConfigError("disk_paths must be a list of paths")
    for key in ("ports", "urls"):
        if key in raw and not isinstance(raw[key], list):
            raise ConfigError(f"{key} must be a list")
    return Config(
        thresholds=_thresholds(raw.get("thresholds") or {}),
        disk_paths=tuple(disk),
        ports=_ports(raw.get("ports", [])),
        urls=_urls(raw.get("urls", [])),
        cpu_sample_seconds=_number(raw.get("cpu_sample_seconds", 1), "cpu_sample_seconds", 0, 30),
    )


def load_config(path: str | Path | None) -> Config:
    if path is None:
        return Config()
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc.strerror}") from exc
    try:
        return parse_config(yaml.safe_load(text))
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path} is not valid YAML") from exc
