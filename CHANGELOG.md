# Changelog

All notable changes to this project are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-11-28

First public release.

### Added

- Command line tool `healthmon` checking CPU, memory, disk, service ports and URLs
- YAML configuration with validation and clear error messages
- Colour console alerts, quiet mode, watch mode and Nagios-style exit codes
- JSON Lines and CSV logs with formula-injection protection
- 50 tests with 100% line coverage; CI on Python 3.10, 3.12 and 3.13 with Ruff, Bandit, pip-audit and a Docker build
- Dockerfile, docker-compose and systemd examples; deploy notes for a free-tier VM
- Scheduled GitHub Actions uptime check of the other portfolio projects

[1.0.0]: https://github.com/magongo1816-cpu/server-health-monitor/releases/tag/v1.0.0
