import pytest

from healthmon.config import Config, ConfigError, load_config, parse_config


def test_empty_config_uses_defaults():
    assert parse_config(None) == Config()
    assert parse_config({}).disk_paths == ("/",)


def test_full_config():
    cfg = parse_config(
        {
            "thresholds": {"cpu_warn": 50, "cpu_crit": 70},
            "disk_paths": ["/", "/data"],
            "ports": [{"host": "db", "port": 5432, "name": "postgres", "timeout": 1}, {"port": 22}],
            "urls": [
                "https://example.com",
                {"url": "http://localhost:8080/health", "expect_status": 204, "slow_ms": 500},
            ],
            "cpu_sample_seconds": 0.5,
        }
    )
    assert cfg.thresholds.cpu_warn == 50 and cfg.thresholds.memory_warn == 80
    assert cfg.ports[0].label == "postgres" and cfg.ports[1].host == "127.0.0.1"
    assert cfg.urls[0].url == "https://example.com" and cfg.urls[1].expect_status == 204
    assert cfg.cpu_sample_seconds == 0.5


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("text", "mapping"),
        ({"thresholds": {"cpu_warn": 99, "cpu_crit": 50}}, "must not be above"),
        ({"thresholds": {"cpu_warn": 120}}, "between"),
        ({"thresholds": {"cpu_warn": "high"}}, "must be a number"),
        ({"thresholds": {"cpu_warn": True}}, "must be a number"),
        ({"disk_paths": []}, "disk_paths"),
        ({"disk_paths": "/"}, "disk_paths"),
        ({"ports": {"port": 1}}, "ports must be a list"),
        ({"ports": [{"host": "x"}]}, "needs a port"),
        ({"ports": [{"port": 70000}]}, "between"),
        ({"urls": [{"name": "x"}]}, "needs a url"),
        ({"urls": ["ftp://example.com"]}, "http://"),
        ({"urls": ["file:///etc/passwd"]}, "http://"),
    ],
)
def test_bad_values_are_rejected_with_a_clear_message(raw, message):
    with pytest.raises(ConfigError, match=message):
        parse_config(raw)


def test_load_config(tmp_path):
    path = tmp_path / "c.yml"
    path.write_text("ports:\n  - port: 80\n", encoding="utf-8")
    assert load_config(path).ports[0].port == 80
    assert load_config(None) == Config()


def test_load_config_errors(tmp_path):
    with pytest.raises(ConfigError, match="cannot read"):
        load_config(tmp_path / "missing.yml")
    bad = tmp_path / "bad.yml"
    bad.write_text("ports: [unclosed", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid YAML"):
        load_config(bad)


def test_example_config_is_valid():
    from pathlib import Path

    cfg = load_config(Path(__file__).parent.parent / "examples" / "config.example.yml")
    assert cfg.ports and cfg.urls
