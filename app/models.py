"""Domain enums and data transfer objects for the closed loop."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class IntentionState(str, Enum):
    """Member intention on a recommendation card (returned by the mid-platform API)."""

    INTERESTED = "interested"
    DECLINED = "declined"
    PENDING = "pending"


class RecordType(str, Enum):
    """Business record types handled by the matchmaking loop."""

    MATCHMAKING_MEETING = "matchmaking_meeting"
    RECOMMENDATION = "recommendation"


class RecordStatus(str, Enum):
    """Record status machine: scheduled -> held -> (completed)."""

    SCHEDULED = "scheduled"
    HELD = "held"
    COMPLETED = "completed"
    CLOSED = "closed"


class MeetingFormat(str, Enum):
    ONLINE = "online"
    ROOM = "room"


class Recommendation(BaseModel):
    id: int
    publish_org_id: int
    target_org_id: int
    publisher_contact: Optional[str] = None
    target_contact: Optional[str] = None
    is_closed: bool = False
    close_reason: Optional[str] = None
    intention: IntentionState = IntentionState.PENDING


class IntentionUpdate(BaseModel):
    """Inbound intention state pushed from the mini-program to the mid-platform."""

    org_id: int
    state: IntentionState


class Participant(BaseModel):
    org_id: int
    name: str


class MeetingCreate(BaseModel):
    recommendation_id: int
    publisher_org_id: int
    partner_org_id: int
    scheduled_at: datetime
    meeting_format: MeetingFormat
    participants: List[Participant] = Field(default_factory=list)
    room_id: Optional[str] = None


class MinutesCreate(BaseModel):
    summary: str
    next_step: str


class MeetingRecord(BaseModel):
    id: int
    record_type: RecordType
    status: RecordStatus
    recommendation_id: int
    publisher_org_id: int
    partner_org_id: int
    scheduled_at: datetime
    meeting_format: MeetingFormat
    participants: List[Participant] = Field(default_factory=list)
    room_booking_ref: Optional[str] = None
    held_at: Optional[datetime] = None
    minutes_summary: Optional[str] = None
    minutes_next_step: Optional[str] = None
    # True once the counterparty (target side) accepted the meeting invite.
    target_confirmed: bool = False


class TimelineEntry(BaseModel):
    id: int
    org_id: int
    record_id: Optional[int] = None
    kind: str
    text: str
    created_at: datetime
