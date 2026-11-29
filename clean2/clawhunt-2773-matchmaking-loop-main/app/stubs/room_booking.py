"""Meeting-room booking stub (S3-RES external dependency not ready).

Integration point: when ROOM_BOOKING_BASE_URL is set the client calls the real
upstream; otherwise it falls back to this local stub and returns a synthetic
booking reference so the closed loop can run end-to-end. See README "会议室预订对接点".
"""
from __future__ import annotations

import hashlib
from typing import Optional

import httpx

from ..config import settings


class RoomBookingStub:
    """Deterministic local stub: same room + time yields the same reference."""

    def book(self, room_id: str, scheduled_at_iso: str) -> str:
        seed = f"{room_id}|{scheduled_at_iso}".encode("utf-8")
        digest = hashlib.sha256(seed).hexdigest()[:8].upper()
        return f"STUB-ROOM-{digest}"


def book_room(room_id: str, scheduled_at_iso: str) -> Optional[str]:
    """Book a room, preferring the configured upstream, else the stub."""
    mode = settings.room_booking_mode
    base_url = settings.room_booking_base_url
    if mode != "stub" and base_url:
        try:
            resp = httpx.post(
                base_url.rstrip("/") + "/rooms/bookings",
                json={"room_id": room_id, "scheduled_at": scheduled_at_iso},
                timeout=settings.room_booking_timeout_seconds,
            )
            resp.raise_for_status()
            return resp.json().get("booking_ref")
        except Exception:  # upstream unavailable -> degrade to stub, never crash the loop
            return RoomBookingStub().book(room_id, scheduled_at_iso)
    return RoomBookingStub().book(room_id, scheduled_at_iso)
