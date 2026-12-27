#!/usr/bin/env bash
# End-to-end check of the running stack: app -> Prometheus -> Grafana.
# Run after `docker compose up -d` and some traffic.
set -euo pipefail
PROM="${PROM:-http://localhost:9090}"
GRAFANA="${GRAFANA:-http://localhost:3000}"
GRAFANA_AUTH="admin:${GRAFANA_ADMIN_PASSWORD:-admin}"

fail() { echo "FAIL: $*" >&2; exit 1; }

wait_for() {  # wait_for <description> <command...>
  local what="$1"; shift
  for _ in $(seq 1 60); do
    if "$@" > /dev/null 2>&1; then echo "OK:   $what"; return 0; fi
    sleep 2
  done
  fail "$what (timed out after 120s)"
}

prom_query() {  # prints the first result value of a PromQL query, or nothing
  curl -fsS --get "$PROM/api/v1/query" --data-urlencode "query=$1" \
    | python3 -c 'import json,sys; r=json.load(sys.stdin)["data"]["result"]; print(r[0]["value"][1] if r else "")'
}

prom_has_data() { [ -n "$(prom_query "$1")" ]; }

target_up() {
  curl -fsS "$PROM/api/v1/targets" | python3 -c '
import json, sys
t = [x for x in json.load(sys.stdin)["data"]["activeTargets"] if x["labels"]["job"] == "task-api"]
sys.exit(0 if t and t[0]["health"] == "up" else 1)'
}

rules_loaded() {
  curl -fsS "$PROM/api/v1/rules" | python3 -c '
import json, sys
names = {r["name"] for g in json.load(sys.stdin)["data"]["groups"] for r in g["rules"]}
missing = {"TaskApiDown", "HighErrorRate", "SlowRequests"} - names
sys.exit(1 if missing else 0)'
}

grafana_ds_healthy() {
  curl -fsS -u "$GRAFANA_AUTH" "$GRAFANA/api/datasources/uid/prometheus/health" | grep -q '"status":"OK"'
}

grafana_dashboard() {
  curl -fsS -u "$GRAFANA_AUTH" "$GRAFANA/api/dashboards/uid/task-api" | grep -q '"title":"Task API"'
}

grafana_query_returns_data() {  # query Prometheus *through* Grafana, like a panel does
  curl -fsS -u "$GRAFANA_AUTH" -H 'content-type: application/json' "$GRAFANA/api/ds/query" -d '{
    "from": "now-5m", "to": "now",
    "queries": [{"refId": "A", "datasource": {"uid": "prometheus"},
                 "expr": "sum(rate(http_requests_total{job=\"task-api\"}[1m]))",
                 "instant": true}]}' \
  | python3 -c '
import json, sys
frames = json.load(sys.stdin)["results"]["A"].get("frames", [])
values = frames[0]["data"]["values"] if frames else []
sys.exit(0 if values and values[-1] and values[-1][0] > 0 else 1)'
}

wait_for "Prometheus is ready"                        curl -fsS "$PROM/-/ready"
wait_for "Prometheus scrapes the app (target up)"      target_up
wait_for "Alert rules are loaded"                      rules_loaded
wait_for "Request counter has data"                    prom_has_data 'sum(http_requests_total{job="task-api"})'
wait_for "Request rate is non-zero"                    prom_has_data 'sum(rate(http_requests_total{job="task-api"}[1m])) > 0'
wait_for "Latency histogram has data"                  prom_has_data 'histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{job="task-api"}[5m])))'
wait_for "404s are recorded on the route template"     prom_has_data 'http_requests_total{job="task-api", path="/tasks/{task_id}", status="404"}'
wait_for "Grafana is up"                               curl -fsS "$GRAFANA/api/health"
wait_for "Grafana datasource is healthy"               grafana_ds_healthy
wait_for "Dashboard is provisioned"                    grafana_dashboard
wait_for "Grafana returns live data from Prometheus"   grafana_query_returns_data

echo
echo "All checks passed. Requests recorded: $(prom_query 'sum(http_requests_total{job="task-api"})')"
