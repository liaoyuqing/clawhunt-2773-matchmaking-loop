"""Contact-field stripping for the mini-program detail interface (AC2).

Rule: before BOTH sides confirm, the mini-program payload must not contain the
counterparty's contact field. Only the publisher contact is the "other party"
contact for a target-side viewer and vice versa; a member never sees their own
counterparty contact until both sides accepted.
"""
from __future__ import annotations

from typing import Dict

CONTACT_FIELDS = ("contact", "contact_phone", "contact_wechat", "contact_email")


def build_mini_detail(rec, viewer_org_id: int, both_confirmed: bool) -> Dict:
    if viewer_org_id == rec.publish_org_id:
        counterpart = rec.target_org_id
        counterpart_contact = rec.target_contact
        own_contact = rec.publisher_contact
    else:
        counterpart = rec.publish_org_id
        counterpart_contact = rec.publisher_contact
        own_contact = rec.target_contact

    payload: Dict = {
        "recommendation_id": rec.id,
        "viewer_org_id": viewer_org_id,
        "counterpart_org_id": counterpart,
        "intention": rec.intention.value,
        "is_closed": rec.is_closed,
        "close_reason": rec.close_reason,
        "both_confirmed": both_confirmed,
        # The viewer's own contact is always safe to echo back to themselves.
        "own_contact": own_contact,
    }

    if both_confirmed:
        payload["contact"] = counterpart_contact
    # When not both-confirmed we intentionally omit every contact field of the
    # counterpart (see test_ac2 for the negative assertion).
    return payload


def strip_contact(payload: Dict) -> Dict:
    cleaned = dict(payload)
    for field in CONTACT_FIELDS:
        cleaned.pop(field, None)
    return cleaned
