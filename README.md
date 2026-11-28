# Server Health Monitor

**Live demo:** it is a command line tool, so the demo is the [sample output](#sample-output) below and the scheduled [Uptime check](.github/workflows/uptime.yml) runs in this repo's Actions tab (it skips itself until the `OWNER` placeholders in `examples/uptime.yml` are replaced with real URLs).

## The problem it solves

When a small server or a hosted app quietly runs out of disk, memory or a crashed service, the first person to notice is usually a customer. Full monitoring stacks fix that but take an afternoon to set up and a server of their own to run. `healthmon` is the small version: one command that checks CPU, memory and disk, whether service ports accept connections, and whether URLs answer with the right status fast enough. It prints clear alerts, keeps JSON and CSV logs for later, and its exit code works in cron jobs, systemd, CI and shell scripts.

I built it to practise the basics an IT support or cloud role needs: reading system metrics, handling failures without crashing, logging, containers and scheduled automation.

### Sample output

Real output from a run against a local test server, where one service is down and one page is missing:

```
[OK  ] CPU at 0.8%
[OK  ] Memory at 21.8%
[OK  ] Disk / at 5.1%
[OK  ] web accepts connections (2 ms)
[CRIT] database (127.0.0.1:59999) is down: Connection refused
[OK  ] local-site returned 200 in 2 ms
[CRIT] missing-page returned 404, expected 200
2 critical, 0 warning out of 7 checks
```

The process exits with code 2 here, and one row per check is appended to the logs:

```
{"timestamp": "2026-11-28T21:14:16+00:00", "host": "demo-box", "check": "disk", "target": "/", "status": "OK", "value": 5.1, "message": "Disk / at 5.1%"}
```

## What I learned

- Thresholds need a defined boundary. "Warn at 80" must mean 80 exactly is a warning, and I wrote parametrised tests at each edge so that never drifts.
- A monitor must never crash on the thing it monitors. Every check turns a timeout, refused connection or unreadable path into a CRITICAL result instead of an exception, so one dead service does not hide the others.
- Testing code that depends on a live machine means faking the machine: psutil is replaced with known values in most tests, and real sockets and a throwaway HTTP server cover the network checks.
- Logs are data too. Spreadsheet programs run cells that start with `=`, `+`, `-` or `@` as formulas, so the CSV writer neutralises those and a test proves it.
- Redirects are a status, not a detail. A site that redirects to a login page is not "up", so URL checks do not follow redirects unless you expect one.
- Free hosting sleeps. Render and Streamlit apps take up to a minute to wake, which changed how I set timeouts for the uptime workflow.

## What it checks

| Check | How | Alert levels |
|---|---|---|
| CPU | percent used over a short sample (psutil) | warn and critical thresholds |
| Memory | percent of RAM used | warn and critical thresholds |
| Disk | percent used for each path you list | warn and critical thresholds |
| Service ports | opens a TCP connection to host and port | critical if refused or timed out |
| URLs | GET request, compares the status code, measures response time | critical on wrong status or unreachable, warning if slower than `slow_ms` |

## Install and run

Needs Python 3.10 or newer.

```bash
pip install .                    # or: pip install -e ".[dev]" to work on it
healthmon                        # CPU, memory and disk of "/" with default thresholds
healthmon -c examples/config.example.yml --json health.jsonl --csv health.csv
healthmon -c config.yml -q --watch 60     # every minute, print only problems
healthmon --only port,url -c config.yml   # a subset of checks
```

| Option | Meaning |
|---|---|
| `-c, --config FILE` | YAML with thresholds, disk paths, ports and URLs (see [examples/config.example.yml](examples/config.example.yml)) |
| `--json FILE`, `--csv FILE` | append one row per check per run (the CSV header is written once) |
| `--only cpu,memory,disk,port,url` | run a subset |
| `-q, --quiet` | print only warnings and critical results |
| `-w, --watch SECONDS` | repeat until Ctrl+C |
| `--host-name NAME` | host name written into the logs (default: this machine) |

Exit codes: `0` all fine, `1` warnings, `2` critical, `3` bad configuration or arguments. The config is validated before anything runs, with a clear message for each mistake (thresholds out of order, ports out of range, `file://` URLs and so on).

## Docker

```bash
docker build -t healthmon .
docker run --rm healthmon --only memory,disk
```

## Deploy

[docs/DEPLOY.md](docs/DEPLOY.md) explains how to run it on a free-tier cloud VM with systemd (including log rotation), with Docker Compose, or without any server using the scheduled GitHub Actions workflow. Creating the VM needs a cloud account, which I have not done, so there is no running server to link to.

## Scheduled uptime check

[`.github/workflows/uptime.yml`](.github/workflows/uptime.yml) pings the live demo sites of my other projects every 30 minutes using this very tool, and fails (so GitHub emails me) if one is down. The URLs are in [examples/uptime.yml](examples/uptime.yml); it skips itself until the `OWNER` placeholders are replaced with real addresses.

## Tests

```bash
pip install -e ".[dev]"
pytest          # 50 tests, fails under 85% coverage
ruff check .
bandit -r healthmon
```

50 tests, **100% line coverage** of the `healthmon` package. They cover threshold boundaries, faked CPU/memory/disk readings, real open and closed ports, a real local HTTP server for 200, 500, slow and redirect responses, configuration validation with every error message, JSON and CSV logging (appending, header once, formula injection), colour and quiet output, exit codes and watch mode. CI runs them on Python 3.10, 3.12 and 3.13, plus Ruff, Bandit, pip-audit and a Docker build.

## Project structure

```
healthmon/
  cli.py      arguments, run once or watch
  config.py   YAML loading and validation
  checks.py   cpu, memory, disk, port and url checks (never raise)
  logs.py     JSON Lines and CSV writers
  alerts.py   console report and exit codes
tests/        pytest suite
examples/     config, uptime config, systemd unit, docker compose
docs/DEPLOY.md
Dockerfile
.github/workflows/  ci.yml, uptime.yml
```

## Limitations

- Alerts go to the console and the exit code only; there is no email, Slack or SMS sender built in (the deploy notes show a one-line `curl` hook).
- It reports the current state on every run and does not remember the last one, so a `--watch` loop repeats an alert on every cycle.
- Checks run one after another, so many slow URLs make a long run.
- It shows what the machine it runs on sees; it is not a replacement for a full monitoring system.

## Demo logins and data

There are no logins. The sample output above comes from a local test server on the author's machine, and the tests use made-up services only. Nothing in the repo contains credentials; the config files hold host names and thresholds, not secrets.

## How I would scale this

One `healthmon` process watches one machine, which is the right size for a handful of servers. For a fleet I would keep the same checks but run them as small agents that push their results to a central collector, store the results in a time-series database such as Prometheus and show them in Grafana. Alerts would need state so a problem is announced once and again when it clears, grouped by service, and routed to email, Slack or an on-call tool. Checks would run concurrently so many slow URLs do not delay the rest, and configuration would come from one place instead of a file per machine.

## Tech

Python, psutil, PyYAML, pytest, Ruff, Bandit, Docker, systemd, GitHub Actions.

## Licence

MIT, see [LICENSE](LICENSE).

## About

Built by Nkosingimele Magongo, a software engineering graduate based in South Africa, as part of my portfolio.

- GitHub: https://github.com/OWNER
- LinkedIn: https://www.linkedin.com/in/nkosingimele-magongo-947272266/
- More about the project history: [CHANGELOG.md](CHANGELOG.md) and what I would build next: [docs/ROADMAP.md](docs/ROADMAP.md)
