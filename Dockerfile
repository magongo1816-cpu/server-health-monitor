FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY healthmon ./healthmon
RUN pip install --no-cache-dir .

# Logs go to /data so they can be a mounted volume. Run as a normal user.
RUN useradd --create-home --uid 10001 monitor && mkdir /data && chown monitor /data
USER monitor
VOLUME /data

# Mount a config file at /config/config.yml, or the defaults (CPU, memory, disk) are used.
ENTRYPOINT ["healthmon"]
CMD ["--json", "/data/health.jsonl", "--csv", "/data/health.csv"]
