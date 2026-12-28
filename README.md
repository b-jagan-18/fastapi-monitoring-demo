# fastapi-monitoring-demo

[![CI](https://github.com/b-jagan-18/fastapi-monitoring-demo/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/b-jagan-18/fastapi-monitoring-demo/actions/workflows/ci.yml)

A FastAPI service instrumented with **Prometheus** metrics, a **Grafana** dashboard and alert rules, all provisioned as code and run with Docker Compose. It also has an **end-to-end CI test** that proves metrics flow from the app through Prometheus to Grafana and that alerts really fire.

![Grafana dashboard](docs/images/grafana-dashboard.png)

## Quick start

```bash
docker compose up -d --build --wait
./scripts/generate_traffic.sh 150 http://localhost:8000 0.5
```

| Service | URL |
|---|---|
| App | http://localhost:8000 (metrics at `/metrics`, API docs at `/docs`) |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 (dashboard is the home page; admin login `admin` / `admin` by default) |

Set `GRAFANA_ADMIN_PASSWORD` before starting the stack for anything other than a local demo. Grafana only reads it the **first** time it starts, so if you change it later, also run `docker compose down -v` to reset Grafana's data volume. All ports are bound to `127.0.0.1`.

**See an alert fire:** run `docker compose stop app`, then watch http://localhost:9090/alerts. Within about 30 seconds `TaskApiDown` goes *pending*, then *firing*. Bring the app back with `docker compose start app`.

## What's inside

**Metrics** (`app/metrics.py`):

| Metric | Type | Labels |
|---|---|---|
| `http_requests_total` | Counter | `method`, `path` (route template), `status` |
| `http_request_duration_seconds` | Histogram (1ms – 2.5s buckets) | `method`, `path` |
| `http_requests_in_progress` | Gauge | none |
| `tasks_created_total` | Counter | none |
| `tasks_stored` | Gauge | none |

Paths are recorded as route templates (`/tasks/{task_id}`), not raw URLs, so the number of time series stays bounded. A wrong method on a known route (405) keeps the route's template, and unknown URLs are all recorded as `unmatched`.

**Alerts** (`monitoring/prometheus/alerts.yml`): `TaskApiDown`, `HighErrorRate` (more than 5% 5xx), `SlowRequests` (p95 above 500ms). Each one has unit tests in `alerts_test.yml` covering both when it should fire and when it should stay quiet.

**Dashboard** (`monitoring/grafana/dashboards/task-api.json`): request rate, error rate, p50/p95/p99 latency, traffic by route and status, in-flight requests, scrape health.

## CI

| Job | What it checks |
|---|---|
| Lint & unit tests | ruff, pytest with warnings treated as errors: API behaviour, input validation, concurrent writes, and metrics labels |
| Validate config | `promtool check config`, `promtool test rules` (alert unit tests), `docker compose config` |
| End-to-end | Starts the stack, sends traffic, then checks the target is up, rules are loaded, the counter, rate and histogram have data, Grafana's datasource is healthy, the dashboard is provisioned, Grafana returns live data, and `TaskApiDown` fires when the app is stopped. Saves screenshots as an artifact. |

All actions are pinned to commit SHAs. Dependabot updates actions, pip packages and Docker images weekly.

## Project layout

```
app/                         FastAPI app + metrics middleware
tests/                       unit tests
monitoring/prometheus/       scrape config, alert rules and their unit tests
monitoring/grafana/          datasource, dashboard provider, dashboard JSON
scripts/generate_traffic.sh  sends mixed traffic (200/201/204/404/422)
scripts/verify_stack.sh      end-to-end checks: app -> Prometheus -> Grafana
scripts/verify_alert.sh      stops the app and waits for TaskApiDown to fire
scripts/screenshots.py       Playwright screenshots used in CI
compose.yaml                 the whole stack
```

## Article

📖 [Monitoring a FastAPI app with Prometheus and Grafana (and testing it in CI)](https://dev.to/moon_knight/monitoring-a-fastapi-app-with-prometheus-and-grafana-and-testing-it-in-ci-3o47): a step-by-step walkthrough of this project, including the bugs found while building it.
