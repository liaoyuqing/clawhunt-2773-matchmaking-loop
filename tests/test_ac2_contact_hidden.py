"""AC2: 双方确认前，小程序详情接口不返回对方的联系方式字段.

Reverse assertion: once both sides confirm (a matchmaking meeting record exists and
the target side accepted the invite), the counterpart's contact IS returned, which
proves the earlier omission is a real gate rather than a missing field.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

PUBLISHER_CONTACT = "13800000001"  # 甲 (org 1001)
TARGET_CONTACT = "13800000002"  # 乙 (org 1002)
CONTACT_KEYS = ("contact", "contact_phone", "contact_wechat", "contact_email")


def _mini_detail(client, rec_id, viewer_org_id):
    resp = client.get(f"/api/v1/mini/recommendations/{rec_id}", params={"viewer_org_id": viewer_org_id})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_ac2_contact_hidden_before_confirmation(client, seeded):
    rec_a = seeded["rec_a"]

    # Before any confirmation: neither side sees the counterpart's contact field.
    for viewer in (1001, 1002):
        body = _mini_detail(client, rec_a, viewer)
        assert body["both_confirmed"] is False, body
        for key in CONTACT_KEYS:
            assert key not in body, f"leaked counterpart contact field {key}: {body}"

    # No counterpart phone number appears in either payload (raw text check).
    body_a_text = json.dumps(_mini_detail(client, rec_a, 1001), ensure_ascii=False)
    body_b_text = json.dumps(_mini_detail(client, rec_a, 1002), ensure_ascii=False)
    assert TARGET_CONTACT not in body_a_text  # 甲 must not see 乙's number
    assert PUBLISHER_CONTACT not in body_b_text  # 乙 must not see 甲's number


def test_ac2_contact_revealed_after_both_confirm(client, seeded):
    rec_a = seeded["rec_a"]

    # Still hidden right before confirmation.
    pre = _mini_detail(client, rec_a, 1001)
    assert "contact" not in pre and pre["both_confirmed"] is False

    # Creating the matchmaking meeting means both sides confirmed the connection.
    resp = client.post(
        "/api/v1/meetings",
        json={
            "recommendation_id": rec_a,
            "publisher_org_id": 1001,
            "partner_org_id": 1002,
            "scheduled_at": datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc).isoformat(),
            "meeting_format": "online",
            "participants": [
                {"org_id": 1001, "name": "甲方联系人"},
                {"org_id": 1002, "name": "乙方联系人"},
            ],
        },
    )
    assert resp.status_code == 200, resp.text

    after_pub = _mini_detail(client, rec_a, 1001)
    after_tgt = _mini_detail(client, rec_a, 1002)
    assert after_pub["both_confirmed"] is True
    # 甲 now sees 乙's contact; 乙 now sees 甲's contact.
    assert after_pub.get("contact") == f"乙方联系人-虚构-{TARGET_CONTACT}"
    assert after_tgt.get("contact") == f"甲方联系人-虚构-{PUBLISHER_CONTACT}"
