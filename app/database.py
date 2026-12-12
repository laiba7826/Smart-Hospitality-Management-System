"""
SQLite plumbing (infrastructure for the Model layer).

Uses only the standard-library sqlite3 module so the project has no ORM dependency.
The DB path is read at call time from HOTEL_DB_PATH so tests can point at a temp file.
"""
from __future__ import annotations

import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS guests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rooms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    number TEXT NOT NULL UNIQUE,
    room_type TEXT NOT NULL,
    price_per_night REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guest_id INTEGER NOT NULL REFERENCES guests(id),
    room_id INTEGER NOT NULL REFERENCES rooms(id),
    check_in TEXT NOT NULL,
    check_out TEXT NOT NULL,
    adults INTEGER NOT NULL,
    special_requests TEXT,
    add_ons TEXT NOT NULL DEFAULT '[]',
    total_amount REAL NOT NULL,
    state TEXT NOT NULL,
    room_ready INTEGER NOT NULL DEFAULT 0,
    payment_method TEXT,
    payment_status TEXT NOT NULL DEFAULT 'UNPAID',
    payment_reference TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id INTEGER NOT NULL REFERENCES bookings(id),
    event TEXT NOT NULL,
    channel TEXT NOT NULL,
    recipient TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

SEED_ROOMS = [
    ("101", "single"), ("102", "single"), ("103", "single"),
    ("201", "double"), ("202", "double"), ("203", "double"),
    ("301", "suite"), ("302", "suite"),
]


def connect() -> sqlite3.Connection:
    """Open a new connection (one per request; see controllers/deps.py)."""
    path = os.environ.get("HOTEL_DB_PATH", "hotel.db")
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create tables and seed the room inventory on first run."""
    from app.models.catalog import ROOM_RATES  # local import avoids cycles

    conn = connect()
    try:
        with conn:
            conn.executescript(SCHEMA)
            if conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 0:
                conn.executemany(
                    "INSERT INTO rooms (number, room_type, price_per_night) VALUES (?, ?, ?)",
                    [(n, t, ROOM_RATES[t]) for n, t in SEED_ROOMS],
                )
    finally:
        conn.close()
