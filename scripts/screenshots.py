"""Takes screenshots of the Grafana dashboard and Prometheus for the article.

Usage: python scripts/screenshots.py [output_dir]
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "screenshots")
OUT.mkdir(parents=True, exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1600, "height": 1000}, device_scale_factor=1)

    page.goto("http://localhost:3000/d/task-api/task-api?orgId=1&from=now-5m&to=now&kiosk")
    page.wait_for_selector("text=Requests / sec by route", timeout=60_000)
    page.wait_for_timeout(8_000)  # let all panels finish loading
    page.screenshot(path=OUT / "grafana-dashboard.png", full_page=True)

    page.goto("http://localhost:9090/targets")
    page.wait_for_selector("text=task-api", timeout=30_000)
    page.wait_for_timeout(2_000)
    page.screenshot(path=OUT / "prometheus-targets.png")

    page.goto("http://localhost:9090/alerts")
    page.wait_for_selector("text=TaskApiDown", timeout=30_000)
    page.wait_for_timeout(2_000)
    page.screenshot(path=OUT / "prometheus-alerts.png")

    browser.close()

print(f"Screenshots saved to {OUT}/")
