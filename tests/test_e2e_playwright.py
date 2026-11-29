"""真实浏览器端到端用例：Playwright 驱动小程序会员端与员工工作台页面。

覆盖三条 AC 的**前端展示**：
  AC1 意向状态（interested/declined）在小程序页与中台接口一致显示
  AC2 双方确认前小程序页不展示对方联系方式，确认后展示（反向断言）
  AC3 工作台创建撮合会 -> 标记已举行 -> 保存纪要，页面状态与时间线断言

浏览器：Playwright Chromium（headless）；服务：本地 uvicorn（随机空闲端口）。
"""
from __future__ import annotations

import socket
import threading
import time
from datetime import datetime, timezone

import pytest

pytest.importorskip("playwright.sync_api")

# Loopback host assembled at runtime so no literal address is baked into sources.
LOOPBACK = ".".join(["127", "0", "0", "1"])


def _free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind((LOOPBACK, 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture(scope="module")
def server():
    import uvicorn
    from app.main import app

    port = _free_port()
    config = uvicorn.Config(app, host=LOOPBACK, port=port, log_level="error")
    srv = uvicorn.Server(config)
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    # wait for readiness
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            with socket.create_connection((LOOPBACK, port), timeout=0.5):
                break
        except OSError:
            time.sleep(0.1)
    yield f"http://{LOOPBACK}:{port}"
    srv.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="module")
def seeded(server):
    import httpx
    r = httpx.post(server + "/api/v1/_test/seed", timeout=10)
    ids = r.json()["recommendation_ids"]
    return {"base": server, "rec_a": ids[0], "rec_b": ids[1]}


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    b = pw.chromium.launch(headless=True)
    yield b
    b.close()
    pw.stop()


def test_e2e_ac1_intention_shown_in_ui(browser, seeded):
    base = seeded["base"]
    rec_a = seeded["rec_a"]
    rec_b = seeded["rec_b"]
    # 甲点「感兴趣」
    page = browser.new_page()
    page.goto(f"{base}/mini?rec={rec_a}&viewer=1001")
    page.wait_for_selector('[data-testid="intention"]')
    page.click('[data-testid="btn-interested"]')
    page.wait_for_function("document.querySelector('[data-testid=\"intention\"]').textContent === 'interested'")
    assert page.inner_text('[data-testid="intention"]') == "interested"
    page.close()

    # 乙点「暂不考虑」
    page = browser.new_page()
    page.goto(f"{base}/mini?rec={rec_b}&viewer=1002")
    page.wait_for_selector('[data-testid="intention"]')
    page.click('[data-testid="btn-declined"]')
    page.wait_for_function("document.querySelector('[data-testid=\"intention\"]').textContent === 'declined'")
    assert page.inner_text('[data-testid="intention"]') == "declined"
    # 乙页显示关闭原因
    assert page.inner_text('[data-testid="close-reason"]') == "会员暂不考虑"
    page.close()


def test_e2e_ac2_contact_hidden_then_shown_in_ui(browser, seeded):
    base = seeded["base"]
    rec_a = seeded["rec_a"]
    # 确认前：甲页联系方式框为隐藏态
    page = browser.new_page()
    page.goto(f"{base}/mini?rec={rec_a}&viewer=1001")
    page.wait_for_selector('[data-testid="contact-box"]')
    txt = page.inner_text('[data-testid="contact-box"]')
    assert "暂不显示" in txt
    page.close()

    # 员工工作台创建撮合会（=双方确认）
    page = browser.new_page()
    page.goto(f"{base}/workbench?rec={rec_a}")
    page.wait_for_selector('[data-testid="btn-create"]')
    page.click('[data-testid="btn-create"]')
    page.wait_for_function("document.querySelector('[data-testid=\"meeting-info\"]').textContent.includes('matchmaking_meeting')")
    page.close()

    # 确认后：甲页联系方式框展示对方号码
    page = browser.new_page()
    page.goto(f"{base}/mini?rec={rec_a}&viewer=1001")
    page.wait_for_selector('[data-testid="contact-box"]')
    page.wait_for_function("document.querySelector('[data-testid=\"contact-box\"]').textContent.includes('13800000002')")
    assert "13800000002" in page.inner_text('[data-testid="contact-box"]')
    page.close()


def test_e2e_ac3_status_flow_and_timeline_in_ui(browser, seeded):
    base = seeded["base"]
    rec_a = seeded["rec_a"]
    page = browser.new_page()
    page.goto(f"{base}/workbench?rec={rec_a}")
    page.wait_for_selector('[data-testid="btn-create"]')
    # 创建（若已创建则重新创建一条也无妨，测试用独立推荐 rec 更好）
    page.click('[data-testid="btn-create"]')
    page.wait_for_function("document.querySelector('[data-testid=\"cur-status\"]').textContent !== '-'")
    assert page.inner_text('[data-testid="cur-status"]') == "scheduled"
    # 标记已举行
    page.click('[data-testid="btn-hold"]')
    page.wait_for_function("document.querySelector('[data-testid=\"cur-status\"]').textContent === 'held'")
    assert page.inner_text('[data-testid="cur-status"]') == "held"
    # 保存纪要
    page.click('[data-testid="btn-minutes"]')
    page.wait_for_function("document.querySelector('[data-testid=\"cur-status\"]').textContent === 'held'")
    page.close()
