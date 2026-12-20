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
    price_per_night REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'AVAILABLE',
    amenities TEXT NOT NULL DEFAULT '[]',
    assigned_staff_id INTEGER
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
    surcharge_amount REAL NOT NULL DEFAULT 0,
    tax_amount REAL NOT NULL DEFAULT 0,
    pricing_rule TEXT NOT NULL DEFAULT 'standard',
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
CREATE TABLE IF NOT EXISTS staff (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS pricing_rules (
    rule TEXT PRIMARY KEY,
    surcharge_rate REAL NOT NULL,
    tax_rate REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS guest_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id INTEGER NOT NULL UNIQUE REFERENCES bookings(id),
    request TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'OPEN',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

SEED_ROOMS = [
    ("101", "single"), ("102", "single"), ("103", "single"),
    ("201", "double"), ("202", "double"), ("203", "double"),
    ("301", "suite"), ("302", "suite"),
]


def connect() -> sqlite3.Connection:
    """Open a new connection (one per request; see controllers/deps.py)."""
    default_path = "/tmp/hotel.db" if os.environ.get("VERCEL") else "hotel.db"
    path = os.environ.get("HOTEL_DB_PATH") or default_path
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
            room_columns = {row["name"] for row in conn.execute("PRAGMA table_info(rooms)")}
            if "status" not in room_columns:
                conn.execute(
                    "ALTER TABLE rooms ADD COLUMN status TEXT NOT NULL DEFAULT 'AVAILABLE'"
                )
            if "amenities" not in room_columns:
                conn.execute(
                    "ALTER TABLE rooms ADD COLUMN amenities TEXT NOT NULL DEFAULT '[]'"
                )
            if "assigned_staff_id" not in room_columns:
                conn.execute(
                    "ALTER TABLE rooms ADD COLUMN assigned_staff_id INTEGER"
                )
            booking_columns = {
                row["name"] for row in conn.execute("PRAGMA table_info(bookings)")
            }
            for column, definition in {
                "surcharge_amount": "REAL NOT NULL DEFAULT 0",
                "tax_amount": "REAL NOT NULL DEFAULT 0",
                "pricing_rule": "TEXT NOT NULL DEFAULT 'standard'",
            }.items():
                if column not in booking_columns:
                    conn.execute(f"ALTER TABLE bookings ADD COLUMN {column} {definition}")
            if conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 0:
                conn.executemany(
                    "INSERT INTO rooms (number, room_type, price_per_night, amenities) VALUES (?, ?, ?, ?)",
                    [
                        (n, t, ROOM_RATES[t], '["Wi-Fi","Air conditioning"]')
                        for n, t in SEED_ROOMS
                    ],
                )
            if conn.execute("SELECT COUNT(*) FROM staff").fetchone()[0] == 0:
                conn.execute(
                    "INSERT INTO staff (name, email, role, active) "
                    "VALUES ('Demo Housekeeping', 'housekeeping@example.com', "
                    "'housekeeping', 1)"
                )
            if conn.execute("SELECT COUNT(*) FROM pricing_rules").fetchone()[0] == 0:
                conn.executemany(
                    "INSERT INTO pricing_rules (rule, surcharge_rate, tax_rate) "
                    "VALUES (?, ?, ?)",
                    [
                        ("standard", 0.0, 0.10),
                        ("weekend", 0.15, 0.10),
                        ("peak_occupancy", 0.25, 0.10),
                    ],
                )
    finally:
        conn.close()
