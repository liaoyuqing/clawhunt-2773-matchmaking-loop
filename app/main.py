"""FastAPI application exposing the mid-platform + mini-program detail APIs.

Endpoints
---------
Mid-platform (employee workbench / data platform):
  POST /api/v1/recommendations/{rec_id}/intention   push intention state (mini -> mid)
  GET  /api/v1/recommendations/{rec_id}/intention   read intention state (AC1)
  POST /api/v1/meetings                             create matchmaking meeting (AC3)
  POST /api/v1/meetings/{meeting_id}/hold           status scheduled -> held
  POST /api/v1/meetings/{meeting_id}/minutes        save minutes + next step
  GET  /api/v1/meetings/{meeting_id}                read meeting record

Mini-program:
  GET  /api/v1/mini/recommendations/{rec_id}        detail incl. contact gating (AC2)
  GET  /api/v1/mini/timeline                        member timeline

Test/dev helpers (only used by the end-to-end test, fictional data):
  POST /api/v1/_test/seed                           seed two recommendations
  POST /api/v1/_test/reset                          reset in-memory state
"""
from __future__ import annotations

from typing import List

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

from fastapi import Depends

from .config import settings
from .models import (
    IntentionState,
    IntentionUpdate,
    MeetingCreate,
    MinutesCreate,
    RecordStatus,
)
from .services.privacy import build_mini_detail, strip_contact
from .stubs.room_booking import book_room
from .store import store
from .webapp import MINI_HTML, WORKBENCH_HTML

app = FastAPI(title="Memberspace Matchmaking Closed Loop (stub)")


def require_test_enabled() -> None:
    """Gate for the destructive /_test/* helpers.

    Returns 404 (not 403) when disabled so the endpoints are indistinguishable
    from non-existent in a production deployment.
    """
    if not settings.enable_test_endpoints:
        raise HTTPException(status_code=404, detail="Not Found")


def _rec_or_404(rec_id: int):
    rec = store.get_recommendation(rec_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="recommendation not found")
    return rec


# --------------------------------------------------------------------------
# Mini-program -> mid-platform intention push / mid-platform read (AC1)
# --------------------------------------------------------------------------
@app.post("/api/v1/recommendations/{rec_id}/intention")
def push_intention(rec_id: int, body: IntentionUpdate):
    rec = _rec_or_404(rec_id)
    rec = store.set_intention(rec_id, body.org_id, body.state)
    store.add_notification(
        {"kind": "intention", "recommendation_id": rec_id, "org_id": body.org_id, "state": body.state.value}
    )
    return {"recommendation_id": rec.id, "org_id": body.org_id, "intention": rec.intention.value}


@app.get("/api/v1/recommendations/{rec_id}/intention")
def read_intention(rec_id: int):
    rec = _rec_or_404(rec_id)
    return {
        "recommendation_id": rec.id,
        "publish_org_id": rec.publish_org_id,
        "target_org_id": rec.target_org_id,
        "intention": rec.intention.value,
        "is_closed": rec.is_closed,
        "close_reason": rec.close_reason,
    }


# --------------------------------------------------------------------------
# Employee workbench notifications
# --------------------------------------------------------------------------
@app.get("/api/v1/notifications")
def list_notifications():
    return {"items": store.notifications}


# --------------------------------------------------------------------------
# Matchmaking meeting record (AC3)
# --------------------------------------------------------------------------
@app.post("/api/v1/meetings")
def create_meeting(body: MeetingCreate):
    _rec_or_404(body.recommendation_id)
    room_booking_ref = None
    if body.meeting_format.value == "room":
        if not body.room_id:
            raise HTTPException(status_code=422, detail="room_id required for room format")
        room_booking_ref = book_room(body.room_id, body.scheduled_at.isoformat())

    meeting = store.create_meeting(
        recommendation_id=body.recommendation_id,
        publisher_org_id=body.publisher_org_id,
        partner_org_id=body.partner_org_id,
        scheduled_at=body.scheduled_at,
        meeting_format=body.meeting_format,
        participants=body.participants,
        room_booking_ref=room_booking_ref,
    )
    store.add_notification(
        {
            "kind": "meeting_created",
            "meeting_id": meeting.id,
            "record_type": meeting.record_type.value,
            "status": meeting.status.value,
        }
    )
    return _meeting_payload(meeting)


@app.post("/api/v1/meetings/{meeting_id}/hold")
def hold_meeting(meeting_id: int):
    meeting = store.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="meeting not found")
    if meeting.status != RecordStatus.SCHEDULED:
        raise HTTPException(status_code=409, detail=f"illegal transition from {meeting.status.value}")
    meeting = store.mark_held(meeting_id)
    return _meeting_payload(meeting)


@app.post("/api/v1/meetings/{meeting_id}/minutes")
def save_minutes(meeting_id: int, body: MinutesCreate):
    meeting = store.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="meeting not found")
    if meeting.status != RecordStatus.HELD:
        raise HTTPException(status_code=409, detail="minutes can only be saved after the meeting is held")
    meeting = store.save_minutes(meeting_id, body.summary, body.next_step)

    # After minutes are saved, each side's enterprise timeline gains exactly one entry.
    text = f"对接纪要已保存：{body.summary}；下一步：{body.next_step}"
    store.add_timeline(meeting.publisher_org_id, "matchmaking_minutes", text, meeting.id)
    store.add_timeline(meeting.partner_org_id, "matchmaking_minutes", text, meeting.id)
    return _meeting_payload(meeting)


@app.get("/api/v1/meetings/{meeting_id}")
def get_meeting(meeting_id: int):
    meeting = store.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="meeting not found")
    return _meeting_payload(meeting)


def _meeting_payload(meeting) -> dict:
    return {
        "id": meeting.id,
        "record_type": meeting.record_type.value,
        "status": meeting.status.value,
        "recommendation_id": meeting.recommendation_id,
        "publisher_org_id": meeting.publisher_org_id,
        "partner_org_id": meeting.partner_org_id,
        "scheduled_at": meeting.scheduled_at.isoformat(),
        "meeting_format": meeting.meeting_format.value,
        "participants": [p.model_dump() for p in meeting.participants],
        "room_booking_ref": meeting.room_booking_ref,
        "held_at": meeting.held_at.isoformat() if meeting.held_at else None,
        "minutes_summary": meeting.minutes_summary,
        "minutes_next_step": meeting.minutes_next_step,
    }


# --------------------------------------------------------------------------
# Mini-program detail (AC2) and timeline
# --------------------------------------------------------------------------
@app.get("/api/v1/mini/recommendations/{rec_id}")
def mini_detail(rec_id: int, viewer_org_id: int = Query(...)):
    rec = _rec_or_404(rec_id)
    both = store.both_confirmed(rec_id)
    payload = build_mini_detail(rec, viewer_org_id, both)
    return payload


@app.get("/api/v1/mini/timeline")
def mini_timeline(viewer_org_id: int = Query(...)):
    entries = store.timeline_for(viewer_org_id)
    return {
        "org_id": viewer_org_id,
        "count": len(entries),
        "items": [
            {"id": e.id, "kind": e.kind, "text": e.text, "record_id": e.record_id, "created_at": e.created_at.isoformat()}
            for e in entries
        ],
    }


@app.get("/api/v1/meetings/by-recommendation/{rec_id}")
def meeting_by_recommendation(rec_id: int):
    meeting = store.latest_meeting(rec_id)
    if meeting is None:
        return {}
    return _meeting_payload(meeting)


# --------------------------------------------------------------------------
# Front-end pages (driven by real browser automation in tests/test_e2e_playwright.py)
# --------------------------------------------------------------------------
@app.get("/mini", response_class=HTMLResponse)
def mini_page():
    return MINI_HTML


@app.get("/workbench", response_class=HTMLResponse)
def workbench_page():
    return WORKBENCH_HTML


# --------------------------------------------------------------------------
# Test/dev helpers
# --------------------------------------------------------------------------
@app.post("/api/v1/_test/seed", dependencies=[Depends(require_test_enabled)])
def seed():
    store.reset()
    # Enterprise 甲 (org 1001, publisher) and enterprise 乙 (org 1002, target)
    rec_a = store.add_recommendation(
        publish_org_id=1001, target_org_id=1002,
        publisher_contact="甲方联系人-虚构-13800000001",
        target_contact="乙方联系人-虚构-13800000002",
    )
    rec_b = store.add_recommendation(
        publish_org_id=1001, target_org_id=1002,
        publisher_contact="甲方联系人-虚构-13800000001",
        target_contact="乙方联系人-虚构-13800000002",
    )
    return {"recommendation_ids": [rec_a.id, rec_b.id]}


@app.post("/api/v1/_test/reset", dependencies=[Depends(require_test_enabled)])
def reset():
    store.reset()
    return {"ok": True}
