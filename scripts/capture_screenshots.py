"""Capture screenshots of all observability services for lab submission."""
import asyncio
import json
import urllib.request
import base64
from pathlib import Path

SCREENSHOTS_DIR = Path(__file__).parent.parent / "submission" / "screenshots"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

GRAFANA_USER = "admin"
GRAFANA_PASS = "1qaz2wsx3edc@A"


def get_dashboards():
    auth = base64.b64encode(f"{GRAFANA_USER}:{GRAFANA_PASS}".encode()).decode()
    req = urllib.request.Request(
        "http://localhost:3000/api/search?type=dash-db",
        headers={"Authorization": f"Basic {auth}"}
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


async def capture_all():
    from playwright.async_api import async_playwright

    dashboards = get_dashboards()
    print(f"Found {len(dashboards)} dashboards: {[d['title'] for d in dashboards]}")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1440, "height": 900})

        # 1. Metrics endpoint
        print("[1] Capturing metrics endpoint...")
        await page.goto("http://localhost:8000/metrics")
        await page.wait_for_timeout(1000)
        await page.screenshot(path=str(SCREENSHOTS_DIR / "01-metrics-endpoint.png"), full_page=True)
        print("    Saved 01-metrics-endpoint.png")

        # 2. Grafana login
        print("[2] Logging into Grafana...")
        await page.goto("http://localhost:3000/login")
        await page.wait_for_timeout(1500)
        await page.fill('input[name="user"]', GRAFANA_USER)
        await page.fill('input[name="password"]', GRAFANA_PASS)
        await page.click('button[type="submit"]')
        await page.wait_for_timeout(2500)

        # 3. Grafana dashboards list
        print("[3] Capturing Grafana dashboards list...")
        await page.goto("http://localhost:3000/dashboards")
        await page.wait_for_timeout(2000)
        await page.screenshot(path=str(SCREENSHOTS_DIR / "06-grafana-dashboards.png"), full_page=True)
        print("    Saved 06-grafana-dashboards.png")

        # 4. Each dashboard
        for db in dashboards:
            title = db["title"]
            uid = db["uid"]
            print(f"[4] Capturing dashboard: {title}...")
            # Use a 15-minute window to ensure fresh data is visible
            await page.goto(f"http://localhost:3000/d/{uid}?orgId=1&refresh=5s&from=now-15m&to=now")
            await page.wait_for_timeout(5000)

            if "overview" in title.lower():
                fname = "06b-dashboard-overview.png"
            elif "slo" in title.lower() or "burn" in title.lower():
                fname = "06c-slo-burn-rate.png"
            elif "cost" in title.lower() or "token" in title.lower():
                fname = "06d-cost-and-tokens.png"
            else:
                safe = title.lower().replace(" ", "-").replace("/", "-")
                fname = f"06e-{safe}.png"

            await page.screenshot(path=str(SCREENSHOTS_DIR / fname), full_page=True)
            print(f"    Saved {fname}")

        # 5. Prometheus targets
        print("[5] Capturing Prometheus targets...")
        await page.goto("http://localhost:9090/targets")
        await page.wait_for_timeout(1500)
        await page.screenshot(path=str(SCREENSHOTS_DIR / "07a-prometheus-targets.png"), full_page=True)
        print("    Saved 07a-prometheus-targets.png")

        # 6. Prometheus rules
        print("[6] Capturing Prometheus rules...")
        await page.goto("http://localhost:9090/rules")
        await page.wait_for_timeout(1500)
        await page.screenshot(path=str(SCREENSHOTS_DIR / "07b-prometheus-rules.png"), full_page=True)
        print("    Saved 07b-prometheus-rules.png")

        # 7. Alertmanager
        print("[7] Capturing Alertmanager...")
        await page.goto("http://localhost:9093")
        await page.wait_for_timeout(2000)
        await page.screenshot(path=str(SCREENSHOTS_DIR / "08-alertmanager.png"), full_page=True)
        print("    Saved 08-alertmanager.png")

        # 8. Jaeger UI
        print("[8] Capturing Jaeger UI...")
        await page.goto("http://localhost:16686")
        await page.wait_for_timeout(2000)
        await page.screenshot(path=str(SCREENSHOTS_DIR / "09-jaeger-ui.png"), full_page=True)
        print("    Saved 09-jaeger-ui.png")

        # 9. Grafana Explore - Loki
        print("[9] Capturing Grafana Loki Explore...")
        await page.goto("http://localhost:3000/explore")
        await page.wait_for_timeout(3000)
        await page.screenshot(path=str(SCREENSHOTS_DIR / "10-loki-explore.png"), full_page=True)
        print("    Saved 10-loki-explore.png")

        await browser.close()
        print("\n[DONE] All screenshots captured!")
        print(f"Saved to: {SCREENSHOTS_DIR}")


if __name__ == "__main__":
    asyncio.run(capture_all())
