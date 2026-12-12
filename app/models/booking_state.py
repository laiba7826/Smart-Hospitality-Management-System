"""
[PATTERN: State] Booking lifecycle.

    PENDING --confirm--> CONFIRMED --check_in--> CHECKED_IN --check_out--> CHECKED_OUT
       |                     |
       +------ cancel -------+--------> CANCELLED          (CHECKED_IN / CHECKED_OUT / CANCELLED: no cancel)

WHY State: the booking behaves differently depending on its lifecycle stage (can it be paid?
cancelled? checked in?). Instead of `if booking.state == "..."` ladders scattered across the
codebase, each stage is a class that owns its rules. Illegal transitions raise
BookingStateError by default (base class) and each concrete state overrides only what it allows.
Adding a new stage (e.g. NO_SHOW) means adding one class, not editing every caller.

States are stateless, so one shared instance per state is enough (Flyweight-style singletons).
Each transition method returns the BookingEventType it produced; the Facade publishes it.
"""
from __future__ import annotations

from abc import ABC
from typing import TYPE_CHECKING, List

from app.models.errors import BookingStateError
from app.models.events import BookingEventType

if TYPE_CHECKING:  # avoid circular import with entities.py
    from app.models.entities import Booking

PAID = "PAID"
PENDING_COLLECTION = "PENDING_COLLECTION"   # cash on delivery: promised, not yet collected


class BookingState(ABC):
    """[State] Abstract state: every action is illegal unless a concrete state overrides it."""

    name: str = "ABSTRACT"

    def _illegal(self, action: str) -> BookingStateError:
        return BookingStateError(f"Cannot {action} a booking that is {self.name}")

    # --- actions (default = not allowed) -------------------------------------------------
    def confirm(self, booking: "Booking") -> BookingEventType:
        raise self._illegal("confirm")

    def mark_room_ready(self, booking: "Booking") -> BookingEventType:
        raise self._illegal("mark room ready for")

    def check_in(self, booking: "Booking") -> BookingEventType:
        raise self._illegal("check in")

    def check_out(self, booking: "Booking") -> BookingEventType:
        raise self._illegal("check out")

    def cancel(self, booking: "Booking") -> BookingEventType:
        raise self._illegal("cancel")

    # --- state-specific behaviour --------------------------------------------------------
    def can_accept_payment(self) -> bool:
        return False

    def allowed_actions(self, booking: "Booking") -> List[str]:
        return []


class PendingState(BookingState):
    """[State] Booking created, awaiting payment. Payable and cancellable."""
    name = "PENDING"

    def confirm(self, booking):
        # State-specific guard: confirmation requires a payment outcome from the Strategy.
        if booking.payment_status not in (PAID, PENDING_COLLECTION):
            raise BookingStateError("Cannot confirm: payment has not been completed")
        booking._transition_to(CONFIRMED)
        return BookingEventType.BOOKING_CONFIRMED

    def cancel(self, booking):
        booking._transition_to(CANCELLED)
        return BookingEventType.BOOKING_CANCELLED

    def can_accept_payment(self):
        return True

    def allowed_actions(self, booking):
        return ["pay", "cancel"]


class ConfirmedState(BookingState):
    """[State] Paid/guaranteed. Housekeeping marks room ready, then guest may check in."""
    name = "CONFIRMED"

    def mark_room_ready(self, booking):
        if booking.room_ready:
            raise BookingStateError("Room is already marked ready")
        booking.room_ready = True
        return BookingEventType.ROOM_READY      # no state change, but behaviour is state-specific

    def check_in(self, booking):
        if not booking.room_ready:              # state-specific guard
            raise BookingStateError("Cannot check in: room is not ready yet")
        booking._transition_to(CHECKED_IN)
        return BookingEventType.CHECKED_IN

    def cancel(self, booking):
        booking._transition_to(CANCELLED)       # Facade handles the refund side effect
        return BookingEventType.BOOKING_CANCELLED

    def allowed_actions(self, booking):
        actions = ["cancel"]
        actions.insert(0, "check_in" if booking.room_ready else "room_ready")
        return actions


class CheckedInState(BookingState):
    """[State] Guest in house. Cannot cancel; may check out once fully paid."""
    name = "CHECKED_IN"

    def check_out(self, booking):
        if booking.payment_status != PAID:      # state-specific guard
            raise BookingStateError("Cannot check out: outstanding balance")
        booking._transition_to(CHECKED_OUT)
        return BookingEventType.CHECKED_OUT

    def cancel(self, booking):
        raise BookingStateError("Cannot cancel a booking after check-in; check out instead")

    def allowed_actions(self, booking):
        return ["check_out"]


class CheckedOutState(BookingState):
    """[State] Terminal."""
    name = "CHECKED_OUT"


class CancelledState(BookingState):
    """[State] Terminal."""
    name = "CANCELLED"


PENDING = PendingState()
CONFIRMED = ConfirmedState()
CHECKED_IN = CheckedInState()
CHECKED_OUT = CheckedOutState()
CANCELLED = CancelledState()

_BY_NAME = {s.name: s for s in (PENDING, CONFIRMED, CHECKED_IN, CHECKED_OUT, CANCELLED)}

# Bookings in these states hold a room for their date range (used by availability queries).
BLOCKING_STATES = (PENDING.name, CONFIRMED.name, CHECKED_IN.name)


def state_from_name(name: str) -> BookingState:
    """[State] Rehydrate a state object from the string persisted in SQLite."""
    return _BY_NAME[name]
