"""
CONTROLLER layer: dependency wiring.
One SQLite connection per request, and a Facade (with its Observer bus) built on top of it.
"""
from __future__ import annotations

from fastapi import Depends

from app import database
from app.models.facade import HotelBookingFacade
from app.models.observers import build_default_event_bus


def get_conn():
    conn = database.connect()
    try:
        yield conn
    finally:
        conn.close()


def get_facade(conn=Depends(get_conn)) -> HotelBookingFacade:
    return HotelBookingFacade(conn, build_default_event_bus(conn))
