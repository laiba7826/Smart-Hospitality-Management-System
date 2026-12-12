"""
[PATTERN: Facade] HotelBookingFacade: ONE simple entry point over a complicated subsystem.

WHY Facade: placing a booking touches many collaborators: availability/allocation (RoomRepository),
persistence (BookingRepository, GuestRepository), payment (Strategy), lifecycle (State) and
notifications (Observer). Controllers should not orchestrate that. They call one method such as
`facade.pay_booking(id, "card", details)` and the Facade coordinates everything inside a single
DB transaction (`with self.conn:` commits on success, rolls back on any exception).

Orchestration map:
  create_booking -> Room allocation + Booking persistence
  pay_booking    -> Strategy (charge) + State (PENDING->CONFIRMED) + Observer (events)
  mark_room_ready/check_in/check_out/cancel_booking -> State transitions + Strategy (COD settle/refund) + Observer
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date
from typing import List

from app.models.booking_builder import BookingDraft
from app.models.booking_state import PAID, PENDING_COLLECTION
from app.models.entities import Booking, Guest, Room
from app.models.errors import BookingStateError, NoAvailabilityError, PaymentFailedError
from app.models.events import BookingEvent, BookingEventType as E
from app.models.observers import BookingEventSubject
from app.models.payment_strategies import PaymentProcessor, PaymentStrategyFactory
from app.models.repositories import BookingRepository, GuestRepository, NotificationRepository, RoomRepository


@dataclass
class BookingBundle:
    """Aggregate returned to controllers so the View layer has everything it needs to render."""
    booking: Booking
    guest: Guest
    room: Room


class HotelBookingFacade:
    """[Facade] Unified API for the booking workflow (see module docstring)."""

    def __init__(self, conn: sqlite3.Connection, event_bus: BookingEventSubject):
        self.conn = conn
        self.event_bus = event_bus                      # [Observer] Subject
        self._guests = GuestRepository(conn)
        self._rooms = RoomRepository(conn)
        self._bookings = BookingRepository(conn)
        self._notifications = NotificationRepository(conn)

    # ---------------------------------------------------------------- queries
    def list_rooms(self) -> List[Room]:
        return self._rooms.list_all()

    def check_availability(self, room_type: str, check_in: date, check_out: date) -> List[Room]:
        """[Facade] Hides the overlap query behind a one-line call."""
        return self._rooms.list_available(room_type, check_in, check_out)

    def get_booking(self, booking_id: int) -> BookingBundle:
        return self._bundle(self._bookings.get(booking_id))

    def get_notifications(self, booking_id: int) -> List[dict]:
        self._bookings.get(booking_id)  # 404 if missing
        return self._notifications.list_for_booking(booking_id)

    # ---------------------------------------------------------------- commands
    def create_booking(self, draft: BookingDraft) -> BookingBundle:
        """[Facade] Allocate a room + upsert guest + persist a PENDING booking, atomically.
        Input is a BookingDraft produced by the [Builder]; the new Booking starts in the [State] PENDING."""
        with self.conn:
            available = self._rooms.list_available(draft.room_type, draft.check_in, draft.check_out)
            if not available:
                raise NoAvailabilityError(f"No {draft.room_type} rooms available for those dates")
            room = available[0]                               # allocation policy: lowest room number
            guest = self._guests.get_or_create(draft.guest.name, draft.guest.email, draft.guest.phone)
            booking = self._bookings.add(Booking(
                guest_id=guest.id, room_id=room.id, check_in_date=draft.check_in, check_out_date=draft.check_out,
                adults=draft.adults, add_ons=list(draft.add_ons), special_requests=draft.special_requests,
                total_amount=draft.total_amount))
            return BookingBundle(booking, guest, room)

    def pay_booking(self, booking_id: int, method: str, details: dict) -> BookingBundle:
        """[Facade] Pay -> confirm. [Strategy] does the charge, [State] performs PENDING->CONFIRMED,
        [Observer] receives PAYMENT_RECEIVED (if money moved) and BOOKING_CONFIRMED."""
        with self.conn:
            b = self._bookings.get(booking_id)
            if not b.state.can_accept_payment():              # [State] state-specific behaviour
                raise BookingStateError(f"Cannot pay for a booking that is {b.state.name}")

            processor = PaymentProcessor(PaymentStrategyFactory.create(method))   # [Strategy] chosen at runtime
            result = processor.execute(b.total_amount, details)
            if not result.success:
                raise PaymentFailedError(result.message)

            b.payment_method, b.payment_status, b.payment_reference = method, result.status, result.reference
            confirmed_event = b.confirm()                      # [State] transition
            self._bookings.save(b)
            bundle = self._bundle(b)
            if result.status == PAID:                          # COD: no money yet, so no "payment received"
                self._publish(E.PAYMENT_RECEIVED, bundle, amount=b.total_amount, reference=result.reference,
                              method=method)
            self._publish(confirmed_event, bundle, payment_status=b.payment_status, message=result.message)
            return bundle

    def mark_room_ready(self, booking_id: int) -> BookingBundle:
        """[Facade] Housekeeping signal. [State] validates; [Observer] announces ROOM_READY."""
        with self.conn:
            b = self._bookings.get(booking_id)
            event = b.mark_room_ready()
            self._bookings.save(b)
            bundle = self._bundle(b)
            self._publish(event, bundle)
            return bundle

    def check_in(self, booking_id: int) -> BookingBundle:
        """[Facade] [State] CONFIRMED->CHECKED_IN; if the guest chose COD, [Strategy] settles cash now."""
        with self.conn:
            b = self._bookings.get(booking_id)
            event = b.check_in()                               # raises if room not ready / wrong state
            bundle = self._bundle(b)
            if b.payment_status == PENDING_COLLECTION:
                strategy = PaymentStrategyFactory.create(b.payment_method)
                result = PaymentProcessor(strategy).settle(b.total_amount, b.payment_reference)
                b.payment_status = result.status
                self._publish(E.PAYMENT_RECEIVED, bundle, amount=b.total_amount,
                              reference=result.reference, method=b.payment_method)
            self._bookings.save(b)
            self._publish(event, bundle)
            return bundle

    def check_out(self, booking_id: int) -> BookingBundle:
        """[Facade] [State] CHECKED_IN->CHECKED_OUT, then [Observer] notification."""
        with self.conn:
            b = self._bookings.get(booking_id)
            event = b.check_out()
            self._bookings.save(b)
            bundle = self._bundle(b)
            self._publish(event, bundle)
            return bundle

    def cancel_booking(self, booking_id: int) -> BookingBundle:
        """[Facade] [State] decides if cancelling is legal; [Strategy] reverses any payment; [Observer] notifies."""
        with self.conn:
            b = self._bookings.get(booking_id)
            event = b.cancel()
            refund_status = "not_applicable"
            if b.payment_method and b.payment_status in (PAID, PENDING_COLLECTION):
                processor = PaymentProcessor(PaymentStrategyFactory.create(b.payment_method))
                result = processor.refund(b.payment_reference, b.total_amount)
                b.payment_status = result.status
                refund_status = result.status.lower()
            self._bookings.save(b)
            bundle = self._bundle(b)
            self._publish(event, bundle, refund_status=refund_status)
            return bundle

    # ---------------------------------------------------------------- helpers
    def _bundle(self, booking: Booking) -> BookingBundle:
        return BookingBundle(booking, self._guests.get(booking.guest_id), self._rooms.get(booking.room_id))

    def _publish(self, event_type: E, bundle: BookingBundle, **data) -> None:
        """[Observer] Build a BookingEvent and hand it to the Subject."""
        g, r, b = bundle.guest, bundle.room, bundle.booking
        self.event_bus.notify(BookingEvent(
            type=event_type, booking_id=b.id, guest_name=g.name, guest_email=g.email,
            guest_phone=g.phone, room_number=r.number, data=data))
