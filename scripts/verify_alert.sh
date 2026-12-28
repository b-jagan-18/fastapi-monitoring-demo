#!/usr/bin/env bash
# Proves alerting works: stop the app and wait for TaskApiDown to fire.
set -euo pipefail
PROM="${PROM:-http://localhost:9090}"

alert_state() {
  curl -fsS "$PROM/api/v1/alerts" | python3 -c '
import json, sys
states = [a["state"] for a in json.load(sys.stdin)["data"]["alerts"]
          if a["labels"]["alertname"] == "TaskApiDown"]
print(states[0] if states else "inactive")'
}

echo "Stopping the app..."
docker compose stop app

for _ in $(seq 1 60); do
  state=$(alert_state)
  echo "TaskApiDown: $state"
  if [ "$state" = "firing" ]; then
    echo "OK:   TaskApiDown fired"
    if [ -n "${SCREENSHOT_DIR:-}" ]; then
      python scripts/screenshots.py "$SCREENSHOT_DIR" alerts \
        || echo "::warning::Could not take the alert screenshot (the alert itself works)"
    fi
    docker compose start app
    exit 0
  fi
  sleep 3
done
echo "FAIL: TaskApiDown never fired" >&2
exit 1
