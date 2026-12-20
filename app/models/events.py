"""
Event payload shared by the State and Observer patterns.

[PATTERN: Observer] BookingEvent is the message pushed from the Subject to every Observer.
[PATTERN: State]    State classes *return* a BookingEventType after a transition; they do not
                    know about observers. The Facade turns that into a BookingEvent and publishes it.
                    This keeps the two patterns decoupled.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class BookingEventType(str, Enum):
    BOOKING_CONFIRMED = "booking_confirmed"
    PAYMENT_RECEIVED = "payment_received"
    ROOM_READY = "room_ready"
    CHECKED_IN = "checked_in"
    CHECKED_OUT = "checked_out"
    HOUSEKEEPING_UPDATE = "housekeeping_update"
    BOOKING_CANCELLED = "booking_cancelled"


@dataclass(frozen=True)
class BookingEvent:
    type: BookingEventType
    booking_id: int
    guest_name: str
    guest_email: str
    guest_phone: str
    room_number: str
    data: dict = field(default_factory=dict)
    occurred_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))
