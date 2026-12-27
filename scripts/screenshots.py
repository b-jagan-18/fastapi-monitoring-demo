"""Takes screenshots of the monitoring stack for the article.

Usage:
  python scripts/screenshots.py OUTPUT_DIR dashboard   # Grafana dashboard + Prometheus targets
  python scripts/screenshots.py OUTPUT_DIR alerts      # Prometheus alerts page
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1])
MODE = sys.argv[2]
OUT.mkdir(parents=True, exist_ok=True)
TOP = {"x": 0, "y": 0, "width": 1600, "height": 420}  # Prometheus pages are mostly empty below this

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1600, "height": 860})

    if MODE == "dashboard":
        page.goto("http://localhost:3000/d/task-api/task-api?orgId=1&from=now-3m&to=now&kiosk")
        page.wait_for_selector("text=Requests / sec by route", timeout=60_000)
        page.wait_for_timeout(8_000)  # let every panel finish loading
        page.screenshot(path=OUT / "grafana-dashboard.png")

        page.goto("http://localhost:9090/targets")
        page.wait_for_selector("text=task-api", timeout=30_000)
        page.wait_for_timeout(2_000)
        page.screenshot(path=OUT / "prometheus-targets.png", clip=TOP)

    elif MODE == "alerts":
        page.goto("http://localhost:9090/alerts")
        page.wait_for_selector("text=TaskApiDown", timeout=30_000)
        page.get_by_text("TaskApiDown").first.click()  # expand the firing alert
        page.wait_for_timeout(2_000)
        page.screenshot(path=OUT / "prometheus-alert-firing.png", full_page=True)

    else:
        sys.exit(f"unknown mode: {MODE}")

    browser.close()

print(f"{MODE} screenshots saved to {OUT}/")
