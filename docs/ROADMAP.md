# Roadmap

Follow-up work, written so each item can be pasted into a GitHub issue (title, suggested label, description and acceptance criteria). Nothing here is promised; it is what I would do next and in roughly this order.

## 1. Alert state: announce a problem once and when it recovers

**Suggested label:** `enhancement`

Remember the last result so a watch loop does not repeat the same alert every cycle.

**Done when:** State file tested; recovery message printed; exit codes unchanged.

## 2. Webhook and email notifications

**Suggested label:** `enhancement`

Add an optional notifier interface with a webhook implementation (works with Slack and ntfy).

**Done when:** Notifier faked in tests; secrets read from environment variables only.

## 3. Run checks concurrently

**Suggested label:** `performance`

Use a thread pool so slow URLs do not delay the rest.

**Done when:** Total time of 10 slow URLs is close to the slowest one; tests stay deterministic.

## 4. TLS certificate expiry check

**Suggested label:** `enhancement`

Warn when a site's certificate expires in under 14 days.

**Done when:** Unit tests with a generated certificate; configurable thresholds.

## 5. Expose Prometheus metrics

**Suggested label:** `enhancement`

Add a `--metrics-port` mode that serves the latest results in Prometheus text format.

**Done when:** Endpoint tested; documented with a sample Grafana panel.
