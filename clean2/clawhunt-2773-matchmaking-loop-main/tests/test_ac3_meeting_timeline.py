"""AC3: 对接记录的状态流转与双方时间线断言通过.

scheduled -> held, minutes saved after held, and each side's enterprise timeline
gains exactly one entry. Also covers the room-booking stub and illegal transitions.
"""
from __future__ import annotations

from datetime import datetime, timezone


def _create_meeting(client, rec_id, fmt="online", room_id=None):
    payload = {
        "recommendation_id": rec_id,
        "publisher_org_id": 1001,
        "partner_org_id": 1002,
        "scheduled_at": datetime(2026, 12, 2, 14, 30, tzinfo=timezone.utc).isoformat(),
        "meeting_format": fmt,
        "participants": [
            {"org_id": 1001, "name": "甲方联系人"},
            {"org_id": 1002, "name": "乙方联系人"},
        ],
    }
    if room_id:
        payload["room_id"] = room_id
    resp = client.post("/api/v1/meetings", json=payload)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_ac3_status_flow_and_timelines(client, seeded):
    rec_a = seeded["rec_a"]

    meeting = _create_meeting(client, rec_a)
    assert meeting["record_type"] == "matchmaking_meeting"
    assert meeting["status"] == "scheduled"

    # Hold the meeting: scheduled -> held
    held = client.post(f"/api/v1/meetings/{meeting['id']}/hold").json()
    assert held["status"] == "held"
    assert held["held_at"] is not None

    # Illegally holding again must be rejected (state machine guard).
    again = client.post(f"/api/v1/meetings/{meeting['id']}/hold")
    assert again.status_code == 409

    before_pub = client.get("/api/v1/mini/timeline", params={"viewer_org_id": 1001}).json()["count"]
    before_tgt = client.get("/api/v1/mini/timeline", params={"viewer_org_id": 1002}).json()["count"]

    minutes = client.post(
        f"/api/v1/meetings/{meeting['id']}/minutes",
        json={"summary": "双方就资源对接达成初步意向", "next_step": "下周二提供合作清单"},
    )
    assert minutes.status_code == 200, minutes.text

    after_pub = client.get("/api/v1/mini/timeline", params={"viewer_org_id": 1001}).json()
    after_tgt = client.get("/api/v1/mini/timeline", params={"viewer_org_id": 1002}).json()

    # Each side gained exactly one timeline entry after minutes were saved.
    assert after_pub["count"] == before_pub + 1
    assert after_tgt["count"] == before_tgt + 1
    assert "对接纪要已保存" in after_pub["items"][-1]["text"]
    assert "对接纪要已保存" in after_tgt["items"][-1]["text"]
    assert after_pub["items"][-1]["record_id"] == meeting["id"]
    assert after_tgt["items"][-1]["record_id"] == meeting["id"]


def test_ac3_minutes_require_held_status(client, seeded):
    rec_b = seeded["rec_b"]
    meeting = _create_meeting(client, rec_b)
    assert meeting["status"] == "scheduled"
    resp = client.post(
        f"/api/v1/meetings/{meeting['id']}/minutes",
        json={"summary": "x", "next_step": "y"},
    )
    assert resp.status_code == 409


def test_ac3_room_booking_stub(client, seeded):
    rec_a = seeded["rec_a"]
    meeting = _create_meeting(client, rec_a, fmt="room", room_id="ROOM-A101")
    assert meeting["meeting_format"] == "room"
    assert meeting["room_booking_ref"] and meeting["room_booking_ref"].startswith("STUB-ROOM-")
