"""
CONTROLLER layer: dependency wiring.
One SQLite connection per request, and a Facade (with its Observer bus) built on top of it.
"""
from __future__ import annotations

from fastapi import Depends, Header

from app import database
from app.models.facade import HotelBookingFacade
from app.models.observers import build_default_event_bus
from app.models.errors import ForbiddenError


def get_conn():
    conn = database.connect()
    try:
        yield conn
    finally:
        conn.close()


def get_facade(conn=Depends(get_conn)) -> HotelBookingFacade:
    return HotelBookingFacade(conn, build_default_event_bus(conn))


def require_roles(*allowed_roles: str):
    """Optional lightweight role guard; headerless calls remain compatible."""

    def guard(
        x_user_role: str | None = Header(default=None),
        conn=Depends(get_conn),
    ):
        role = x_user_role
        if role not in (None, "") and role not in allowed_roles:
            raise ForbiddenError(
                f"Role '{role}' cannot access this operation"
            )

    return guard
