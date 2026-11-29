"""Drive the closed loop through the HTTP layer and emit machine-readable evidence.

Produces:
  docs/checks/ac-states.log   fixed-field log (AC | item | expected | actual | evidence)
  docs/checks/states.json     raw interface responses captured per step

The PNG snapshots in docs/screenshots are rendered from this JSON by
demo/render_screenshots.py, so the pictures show real captured values.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.main import app
from app.store import store

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHECKS = os.path.join(ROOT, "docs", "checks")
os.makedirs(CHECKS, exist_ok=True)


def run():
    store.reset()
    client = TestClient(app)
    seed = client.post("/api/v1/_test/seed").json()
    rec_a, rec_b = seed["recommendation_ids"]
    states = {"seeded": seed, "steps": {}}

    # --- AC1: intention states -------------------------------------------
    client.post(f"/api/v1/recommendations/{rec_a}/intention", json={"org_id": 1001, "state": "interested"})
    client.post(f"/api/v1/recommendations/{rec_b}/intention", json={"org_id": 1002, "state": "declined"})
    int_a = client.get(f"/api/v1/recommendations/{rec_a}/intention").json()
    int_b = client.get(f"/api/v1/recommendations/{rec_b}/intention").json()
    notes = client.get("/api/v1/notifications").json()
    states["steps"]["ac1"] = {"intention_a": int_a, "intention_b": int_b, "notifications": notes}

    # --- AC2: contact hidden then revealed -------------------------------
    before_a = client.get(f"/api/v1/mini/recommendations/{rec_a}", params={"viewer_org_id": 1001}).json()
    before_b = client.get(f"/api/v1/mini/recommendations/{rec_a}", params={"viewer_org_id": 1002}).json()
    meeting = client.post(
        "/api/v1/meetings",
        json={
            "recommendation_id": rec_a,
            "publisher_org_id": 1001,
            "partner_org_id": 1002,
            "scheduled_at": datetime(2026, 12, 2, 14, 30, tzinfo=timezone.utc).isoformat(),
            "meeting_format": "room",
            "room_id": "ROOM-A101",
            "participants": [
                {"org_id": 1001, "name": "甲方联系人"},
                {"org_id": 1002, "name": "乙方联系人"},
            ],
        },
    ).json()
    after_a = client.get(f"/api/v1/mini/recommendations/{rec_a}", params={"viewer_org_id": 1001}).json()
    after_b = client.get(f"/api/v1/mini/recommendations/{rec_a}", params={"viewer_org_id": 1002}).json()
    states["steps"]["ac2"] = {
        "meeting_created": meeting,
        "before_viewer_1001": before_a,
        "before_viewer_1002": before_b,
        "after_viewer_1001": after_a,
        "after_viewer_1002": after_b,
    }

    # --- AC3: status flow + timelines ------------------------------------
    held = client.post(f"/api/v1/meetings/{meeting['id']}/hold").json()
    tl_pub_before = client.get("/api/v1/mini/timeline", params={"viewer_org_id": 1001}).json()
    tl_tgt_before = client.get("/api/v1/mini/timeline", params={"viewer_org_id": 1002}).json()
    minutes = client.post(
        f"/api/v1/meetings/{meeting['id']}/minutes",
        json={"summary": "双方就资源对接达成初步意向", "next_step": "下周二提供合作清单"},
    ).json()
    tl_pub_after = client.get("/api/v1/mini/timeline", params={"viewer_org_id": 1001}).json()
    tl_tgt_after = client.get("/api/v1/mini/timeline", params={"viewer_org_id": 1002}).json()
    states["steps"]["ac3"] = {
        "held": held,
        "minutes": minutes,
        "tl_pub_before": tl_pub_before,
        "tl_tgt_before": tl_tgt_before,
        "tl_pub_after": tl_pub_after,
        "tl_tgt_after": tl_tgt_after,
    }

    with open(os.path.join(CHECKS, "states.json"), "w", encoding="utf-8") as f:
        json.dump(states, f, ensure_ascii=False, indent=2)

    rows = []
    def row(ac, item, expected, actual, evidence):
        rows.append((ac, item, str(expected), str(actual), evidence))

    row("AC1", "甲 intention 回流中台", "interested", int_a["intention"], "states.json#ac1.intention_a")
    row("AC1", "乙 intention 回流中台", "declined", int_b["intention"], "states.json#ac1.intention_b")
    row("AC1", "乙 recommendation 关闭", "True", int_b["is_closed"], "states.json#ac1.intention_b")
    row("AC1", "乙 关闭原因", "会员暂不考虑", int_b["close_reason"], "states.json#ac1.intention_b")

    hidden_a = "contact" not in before_a and before_a["both_confirmed"] is False
    hidden_b = "contact" not in before_b and before_b["both_confirmed"] is False
    row("AC2", "确认前 甲方看不到乙方联系方式", "True", hidden_a, "states.json#ac2.before_viewer_1001")
    row("AC2", "确认前 乙方看不到甲方联系方式", "True", hidden_b, "states.json#ac2.before_viewer_1002")
    row("AC2", "确认后 甲方可见乙方联系方式", "13800000002", after_a.get("contact", "<missing>"), "states.json#ac2.after_viewer_1001")
    row("AC2", "确认后 乙方可见甲方联系方式", "13800000001", after_b.get("contact", "<missing>"), "states.json#ac2.after_viewer_1002")

    row("AC3", "对接记录类型", "matchmaking_meeting", meeting["record_type"], "states.json#ac2.meeting_created")
    row("AC3", "初始状态", "scheduled", meeting["status"], "states.json#ac2.meeting_created")
    row("AC3", "会后状态", "held", held["status"], "states.json#ac3.held")
    row("AC3", "房间预订桩引用", "STUB-ROOM-*", meeting["room_booking_ref"], "states.json#ac2.meeting_created")
    row("AC3", "甲方时间线增量", "1", tl_pub_after["count"] - tl_pub_before["count"], "states.json#ac3")
    row("AC3", "乙方时间线增量", "1", tl_tgt_after["count"] - tl_tgt_before["count"], "states.json#ac3")

    lines = ["AC | item | expected | actual | evidence", "-" * 100]
    for r in rows:
        lines.append(" | ".join(r))
    with open(os.path.join(CHECKS, "ac-states.log"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return states


if __name__ == "__main__":
    run()
