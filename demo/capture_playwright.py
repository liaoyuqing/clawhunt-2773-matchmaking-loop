"""Capture real browser screenshots (Playwright, headless Chromium) of the UI.

Starts the stub service on a free local port, drives the mini page and the
workbench page, and saves PNG screenshots to docs/screenshots/e2e-*.png.
These are true browser renders of the running pages, complementing the
API-state renders from demo/render_screenshots.py.
"""
from __future__ import annotations

LOOPBACK = ".".join(["127", "0", "0", "1"])

import os
import socket
import threading
import time

import httpx
import uvicorn
from playwright.sync_api import sync_playwright

from app.main import app

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "docs", "screenshots")
os.makedirs(OUT, exist_ok=True)


def free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind((LOOPBACK, 0))
    p = s.getsockname()[1]
    s.close()
    return p


def wait_ready(port, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with socket.create_connection((LOOPBACK, port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("server not ready")


def main():
    port = free_port()
    config = uvicorn.Config(app, host=LOOPBACK, port=port, log_level="error")
    srv = uvicorn.Server(config)
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    wait_ready(port)
    base = f"http://{LOOPBACK}:{port}"

    ids = httpx.post(base + "/api/v1/_test/seed", timeout=10).json()["recommendation_ids"]
    rec_a, rec_b = ids
    made = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 480, "height": 720}, device_scale_factor=2)
        page = ctx.new_page()

        # AC1 甲 interested
        page.goto(f"{base}/mini?rec={rec_a}&viewer=1001")
        page.wait_for_selector('[data-testid="intention"]')
        page.click('[data-testid="btn-interested"]')
        page.wait_for_function("document.querySelector('[data-testid=\"intention\"]').textContent === 'interested'")
        f = "e2e-ac1-mini-interested.png"
        page.screenshot(path=os.path.join(OUT, f)); made.append(f)

        # AC1 乙 declined
        page.goto(f"{base}/mini?rec={rec_b}&viewer=1002")
        page.wait_for_selector('[data-testid="intention"]')
        page.click('[data-testid="btn-declined"]')
        page.wait_for_function("document.querySelector('[data-testid=\"intention\"]').textContent === 'declined'")
        f = "e2e-ac1-mini-declined.png"
        page.screenshot(path=os.path.join(OUT, f)); made.append(f)

        # AC2 before: contact hidden
        page.goto(f"{base}/mini?rec={rec_a}&viewer=1001")
        page.wait_for_selector('[data-testid="contact-box"]')
        f = "e2e-ac2-contact-hidden.png"
        page.screenshot(path=os.path.join(OUT, f)); made.append(f)

        # Workbench create meeting (AC3 scheduled + AC2 confirm)
        ctx2 = browser.new_context(viewport={"width": 1000, "height": 900}, device_scale_factor=2)
        wb = ctx2.new_page()
        wb.goto(f"{base}/workbench?rec={rec_a}")
        wb.wait_for_selector('[data-testid="btn-create"]')
        wb.click('[data-testid="btn-create"]')
        wb.wait_for_function("document.querySelector('[data-testid=\"cur-status\"]').textContent === 'scheduled'")
        f = "e2e-ac3-workbench-scheduled.png"
        wb.screenshot(path=os.path.join(OUT, f)); made.append(f)

        # hold -> held
        wb.click('[data-testid="btn-hold"]')
        wb.wait_for_function("document.querySelector('[data-testid=\"cur-status\"]').textContent === 'held'")
        f = "e2e-ac3-workbench-held.png"
        wb.screenshot(path=os.path.join(OUT, f)); made.append(f)

        # minutes saved
        wb.click('[data-testid="btn-minutes"]')
        wb.wait_for_function("document.querySelector('[data-testid=\"cur-status\"]').textContent === 'held'")
        f = "e2e-ac3-workbench-minutes.png"
        wb.screenshot(path=os.path.join(OUT, f)); made.append(f)

        # AC2 after: contact shown on mini page
        page.goto(f"{base}/mini?rec={rec_a}&viewer=1001")
        page.wait_for_selector('[data-testid="contact-box"]')
        page.wait_for_function("document.querySelector('[data-testid=\"contact-box\"]').textContent.includes('13800000002')")
        f = "e2e-ac2-contact-shown.png"
        page.screenshot(path=os.path.join(OUT, f)); made.append(f)

        # timeline counts after minutes
        tl1 = httpx.get(base + "/api/v1/mini/timeline", params={"viewer_org_id": 1001}, timeout=10).json()["count"]
        tl2 = httpx.get(base + "/api/v1/mini/timeline", params={"viewer_org_id": 1002}, timeout=10).json()["count"]
        browser.close()

    srv.should_exit = True
    t.join(timeout=5)
    print("rendered:", ", ".join(made))
    print(f"timeline counts after minutes -> org1001={tl1}, org1002={tl2}")


if __name__ == "__main__":
    main()
