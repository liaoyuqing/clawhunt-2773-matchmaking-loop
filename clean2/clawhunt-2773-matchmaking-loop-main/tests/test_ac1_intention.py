"""AC1: 甲、乙两种意向状态在中台接口中正确显示.

Scenario: the mini-program pushes 甲's "interested" and 乙's "declined" to the
mid-platform; the mid-platform intention interface must show both states.
"""
from __future__ import annotations

import json

from app.models import IntentionState


def test_ac1_intention_states_shown_in_midplatform(client, seeded):
    rec_a = seeded["rec_a"]  # 甲 (org 1001) is the viewer
    rec_b = seeded["rec_b"]  # 乙 (org 1002) is the viewer

    # 甲 clicks "感兴趣" -> interested; 乙 clicks "暂不考虑" -> declined
    r1 = client.post(
        f"/api/v1/recommendations/{rec_a}/intention",
        json={"org_id": 1001, "state": IntentionState.INTERESTED.value},
    )
    assert r1.status_code == 200, r1.text
    assert r1.json()["intention"] == "interested"

    r2 = client.post(
        f"/api/v1/recommendations/{rec_b}/intention",
        json={"org_id": 1002, "state": IntentionState.DECLINED.value},
    )
    assert r2.status_code == 200, r2.text
    assert r2.json()["intention"] == "declined"

    # Mid-platform read-back: two distinct intention states are displayed correctly.
    a = client.get(f"/api/v1/recommendations/{rec_a}/intention").json()
    b = client.get(f"/api/v1/recommendations/{rec_b}/intention").json()

    assert a["intention"] == "interested"
    assert b["intention"] == "declined"
    # 乙的意向 declined 附带关闭原因「会员暂不考虑」
    assert b["is_closed"] is True
    assert b["close_reason"] == "会员暂不考虑"

    # Employee workbench received 甲's interest notification.
    notes = client.get("/api/v1/notifications").json()["items"]
    assert any(
        n.get("kind") == "intention" and n.get("state") == "interested" and n.get("org_id") == 1001
        for n in notes
    ), json.dumps(notes, ensure_ascii=False)


def test_ac1_unknown_recommendation_returns_404(client):
    resp = client.get("/api/v1/recommendations/999999/intention")
    assert resp.status_code == 404
