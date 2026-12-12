"""
Persistence for the Model layer (plain Repository classes over sqlite3).
No design pattern from the assignment lives here; this is the data-access plumbing the
Facade composes. Booking <-> row mapping is the only non-trivial logic.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date
from typing import List, Optional

from app.models.booking_state import BLOCKING_STATES
from app.models.entities import Booking, Guest, Room
from app.models.errors import NotFoundError


class GuestRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get(self, guest_id: int) -> Guest:
        r = self.conn.execute("SELECT * FROM guests WHERE id=?", (guest_id,)).fetchone()
        if not r:
            raise NotFoundError(f"Guest {guest_id} not found")
        return Guest(id=r["id"], name=r["name"], email=r["email"], phone=r["phone"])

    def get_or_create(self, name: str, email: str, phone: str) -> Guest:
        r = self.conn.execute("SELECT * FROM guests WHERE email=?", (email,)).fetchone()
        if r:
            self.conn.execute("UPDATE guests SET name=?, phone=? WHERE id=?", (name, phone, r["id"]))
            return Guest(id=r["id"], name=name, email=email, phone=phone)
        cur = self.conn.execute("INSERT INTO guests (name, email, phone) VALUES (?,?,?)", (name, email, phone))
        return Guest(id=cur.lastrowid, name=name, email=email, phone=phone)


class RoomRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    @staticmethod
    def _map(r) -> Room:
        return Room(id=r["id"], number=r["number"], room_type=r["room_type"], price_per_night=r["price_per_night"])

    def list_all(self) -> List[Room]:
        return [self._map(r) for r in self.conn.execute("SELECT * FROM rooms ORDER BY number")]

    def get(self, room_id: int) -> Room:
        r = self.conn.execute("SELECT * FROM rooms WHERE id=?", (room_id,)).fetchone()
        if not r:
            raise NotFoundError(f"Room {room_id} not found")
        return self._map(r)

    def list_available(self, room_type: str, check_in: date, check_out: date) -> List[Room]:
        """Rooms of a type with no overlapping booking in a blocking state."""
        marks = ",".join("?" * len(BLOCKING_STATES))
        rows = self.conn.execute(
            f"""SELECT * FROM rooms WHERE room_type=? AND id NOT IN (
                    SELECT room_id FROM bookings
                    WHERE state IN ({marks}) AND check_in < ? AND check_out > ?)
                ORDER BY number""",
            (room_type, *BLOCKING_STATES, check_out.isoformat(), check_in.isoformat()),
        )
        return [self._map(r) for r in rows]


class BookingRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    @staticmethod
    def _map(r) -> Booking:
        return Booking(
            id=r["id"], guest_id=r["guest_id"], room_id=r["room_id"],
            check_in_date=date.fromisoformat(r["check_in"]), check_out_date=date.fromisoformat(r["check_out"]),
            adults=r["adults"], special_requests=r["special_requests"], add_ons=json.loads(r["add_ons"]),
            total_amount=r["total_amount"], state_name=r["state"], room_ready=bool(r["room_ready"]),
            payment_method=r["payment_method"], payment_status=r["payment_status"],
            payment_reference=r["payment_reference"], created_at=r["created_at"],
        )

    def add(self, b: Booking) -> Booking:
        cur = self.conn.execute(
            """INSERT INTO bookings (guest_id, room_id, check_in, check_out, adults, special_requests, add_ons,
                   total_amount, state, room_ready, payment_method, payment_status, payment_reference, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (b.guest_id, b.room_id, b.check_in_date.isoformat(), b.check_out_date.isoformat(), b.adults,
             b.special_requests, json.dumps(b.add_ons), b.total_amount, b.state_name, int(b.room_ready),
             b.payment_method, b.payment_status, b.payment_reference, b.created_at),
        )
        b.id = cur.lastrowid
        return b

    def save(self, b: Booking) -> None:
        self.conn.execute(
            """UPDATE bookings SET state=?, room_ready=?, payment_method=?, payment_status=?, payment_reference=?
               WHERE id=?""",
            (b.state_name, int(b.room_ready), b.payment_method, b.payment_status, b.payment_reference, b.id),
        )

    def get(self, booking_id: int) -> Booking:
        r = self.conn.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        if not r:
            raise NotFoundError(f"Booking {booking_id} not found")
        return self._map(r)


class NotificationRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def add(self, booking_id, event, channel, recipient, message, created_at) -> None:
        self.conn.execute(
            "INSERT INTO notifications (booking_id, event, channel, recipient, message, created_at) VALUES (?,?,?,?,?,?)",
            (booking_id, event, channel, recipient, message, created_at))

    def list_for_booking(self, booking_id: int) -> List[dict]:
        rows = self.conn.execute("SELECT * FROM notifications WHERE booking_id=? ORDER BY id", (booking_id,))
        return [dict(r) for r in rows]
