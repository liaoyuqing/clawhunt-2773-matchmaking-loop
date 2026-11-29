"""In-memory store for the closed-loop stub (fictional data only).

Kept deliberately simple so the end-to-end test can seed two recommendations and
drive the whole flow through the HTTP layer.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

from .models import (
    IntentionState,
    MeetingRecord,
    Recommendation,
    RecordStatus,
    RecordType,
    TimelineEntry,
)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class Store:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.recommendations: Dict[int, Recommendation] = {}
        self.meetings: Dict[int, MeetingRecord] = {}
        self.timelines: Dict[int, List[TimelineEntry]] = {}
        self.notifications: List[dict] = []
        self._rec_seq = 100
        self._meeting_seq = 500
        self._timeline_seq = 900

    # -- recommendations ---------------------------------------------------
    def add_recommendation(
        self,
        publish_org_id: int,
        target_org_id: int,
        publisher_contact: str,
        target_contact: str,
    ) -> Recommendation:
        self._rec_seq += 1
        rec = Recommendation(
            id=self._rec_seq,
            publish_org_id=publish_org_id,
            target_org_id=target_org_id,
            publisher_contact=publisher_contact,
            target_contact=target_contact,
        )
        self.recommendations[rec.id] = rec
        return rec

    def get_recommendation(self, rec_id: int) -> Optional[Recommendation]:
        return self.recommendations.get(rec_id)

    def both_confirmed(self, rec_id: int) -> bool:
        """True only when the publisher side and the target side both accepted.

        A recommendation reaches both-confirmed only after a matchmaking meeting
        record exists for it (the employee side created it after the member showed
        interest). The target side confirms by accepting the meeting invite.
        """
        rec = self.recommendations.get(rec_id)
        if rec is None:
            return False
        meeting = self._meeting_for_recommendation(rec_id)
        if meeting is None:
            return False
        if meeting.status not in (RecordStatus.SCHEDULED, RecordStatus.HELD, RecordStatus.COMPLETED):
            return False
        return bool(meeting.target_confirmed)

    def _meeting_for_recommendation(self, rec_id: int) -> Optional[MeetingRecord]:
        for m in self.meetings.values():
            if m.recommendation_id == rec_id:
                return m
        return None

    def latest_meeting(self, rec_id: int) -> Optional[MeetingRecord]:
        return self._meeting_for_recommendation(rec_id)

    # -- intentions --------------------------------------------------------
    def set_intention(self, rec_id: int, org_id: int, state: IntentionState) -> Recommendation:
        rec = self.recommendations[rec_id]
        rec.intention = state
        if state == IntentionState.DECLINED:
            rec.is_closed = True
            rec.close_reason = "会员暂不考虑"
        return rec

    # -- meetings ----------------------------------------------------------
    def create_meeting(
        self,
        recommendation_id: int,
        publisher_org_id: int,
        partner_org_id: int,
        scheduled_at: datetime,
        meeting_format,
        participants,
        room_booking_ref: Optional[str],
    ) -> MeetingRecord:
        self._meeting_seq += 1
        record = MeetingRecord(
            id=self._meeting_seq,
            record_type=RecordType.MATCHMAKING_MEETING,
            status=RecordStatus.SCHEDULED,
            recommendation_id=recommendation_id,
            publisher_org_id=publisher_org_id,
            partner_org_id=partner_org_id,
            scheduled_at=scheduled_at,
            meeting_format=meeting_format,
            participants=list(participants),
            room_booking_ref=room_booking_ref,
        )
        # target side confirms the invite -> enables contact reveal
        record.target_confirmed = True
        self.meetings[record.id] = record
        return record

    def get_meeting(self, meeting_id: int) -> Optional[MeetingRecord]:
        return self.meetings.get(meeting_id)

    def mark_held(self, meeting_id: int) -> MeetingRecord:
        meeting = self.meetings[meeting_id]
        meeting.status = RecordStatus.HELD
        meeting.held_at = now_utc()
        return meeting

    def save_minutes(self, meeting_id: int, summary: str, next_step: str) -> MeetingRecord:
        meeting = self.meetings[meeting_id]
        meeting.minutes_summary = summary
        meeting.minutes_next_step = next_step
        return meeting

    # -- timeline / notifications -----------------------------------------
    def add_timeline(self, org_id: int, kind: str, text: str, record_id: Optional[int] = None) -> TimelineEntry:
        self._timeline_seq += 1
        entry = TimelineEntry(
            id=self._timeline_seq,
            org_id=org_id,
            record_id=record_id,
            kind=kind,
            text=text,
            created_at=now_utc(),
        )
        self.timelines.setdefault(org_id, []).append(entry)
        return entry

    def timeline_for(self, org_id: int) -> List[TimelineEntry]:
        return list(self.timelines.get(org_id, []))

    def add_notification(self, payload: dict) -> None:
        self.notifications.append(payload)


store = Store()
