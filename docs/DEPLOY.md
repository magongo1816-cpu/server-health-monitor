# Running it on a server

Three ways, from simplest to most "production". All of them stay inside free tiers: the monitor itself needs almost no CPU or memory.

## 1. A free-tier cloud VM with systemd

Works on the always-free VM shapes that cloud providers offer (for example Oracle Cloud Always Free, or a small free-tier instance on AWS or Google Cloud) and on any cheap VPS or a Raspberry Pi. Creating the VM needs an account with the provider, which is the only step that cannot be done from this repo.

```bash
# on the VM (Ubuntu or Debian)
sudo apt-get update && sudo apt-get install -y python3-venv git
sudo useradd --system --create-home --shell /usr/sbin/nologin healthmon
sudo python3 -m venv /opt/healthmon/venv
git clone https://github.com/magongo1816-cpu/server-health-monitor.git /tmp/shm
sudo /opt/healthmon/venv/bin/pip install /tmp/shm

sudo mkdir -p /etc/healthmon /var/log/healthmon
sudo cp /tmp/shm/examples/config.example.yml /etc/healthmon/config.yml   # then edit thresholds, ports, URLs
sudo chown healthmon /var/log/healthmon

sudo cp /tmp/shm/examples/healthmon.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now healthmon
journalctl -u healthmon -f            # alerts appear here
tail -f /var/log/healthmon/health.jsonl
```

The unit runs `healthmon --watch 60 -q`, so every minute it writes to the JSON and CSV logs and prints only problems to the journal. It runs as an unprivileged user, cannot write anywhere except the log folder, and restarts if it crashes.

Rotate the logs so they do not fill a small disk. Create `/etc/logrotate.d/healthmon`:

```
/var/log/healthmon/*.jsonl /var/log/healthmon/*.csv {
    weekly
    rotate 8
    compress
    missingok
    notifempty
    copytruncate
}
```

## 2. Docker

```bash
docker build -t healthmon .
docker run --rm healthmon --only memory,disk                 # one check, then exit
docker compose -f examples/docker-compose.yml up -d          # every minute, logs in examples/logs
```

Inside a container, CPU, memory and disk describe the container's view unless you use `pid: host` as the compose file does. The image runs as a non-root user.

## 3. Scheduled checks from GitHub Actions (no server at all)

`.github/workflows/uptime.yml` runs every 30 minutes on GitHub's free runners, pings the URLs in `examples/uptime.yml` and fails if any is down, which makes GitHub email you. It only checks that sites answer, not CPU or disk of a machine you own. The two GitHub Pages sites are checked now; the Render and Streamlit entries are commented out until those apps are deployed. GitHub may delay or skip scheduled runs when it is busy, and it pauses them in repositories with no activity for 60 days, so treat it as a simple safety net rather than a guarantee.

## Getting alerts somewhere other than the console

The exit code is 0 (all fine), 1 (warnings) or 2 (critical), the same convention as Nagios. That makes it easy to chain:

```bash
healthmon -c config.yml -q || curl -fsS -d "healthmon found a problem on $(hostname)" https://ntfy.sh/YOUR-TOPIC
```
