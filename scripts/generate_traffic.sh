#!/usr/bin/env bash
# Sends a mix of successful and failing requests so the dashboard has data.
# Usage: ./scripts/generate_traffic.sh [rounds] [base_url] [delay_seconds]
set -euo pipefail
ROUNDS="${1:-50}"
BASE="${2:-http://localhost:8000}"
DELAY="${3:-0}"

for i in $(seq 1 "$ROUNDS"); do
  id=$(curl -fsS -X POST "$BASE/tasks" -H 'content-type: application/json' \
        -d "{\"title\": \"task $i\"}" | sed -E 's/.*"id":([0-9]+).*/\1/')
  curl -fsS "$BASE/tasks" > /dev/null
  curl -fsS "$BASE/tasks/$id" > /dev/null
  curl -s -o /dev/null "$BASE/tasks/999999"                      # 404
  curl -s -o /dev/null -X POST "$BASE/tasks" \
       -H 'content-type: application/json' -d '{"title": ""}'    # 422
  if (( i % 2 == 0 )); then
    curl -fsS -X DELETE "$BASE/tasks/$id" > /dev/null
  fi
  sleep "$DELAY"
done
echo "Sent $((ROUNDS * 5 + ROUNDS / 2)) requests to $BASE"
