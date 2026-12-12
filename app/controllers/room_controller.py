"""CONTROLLER layer: room + catalog endpoints. Thin: validate -> call Facade -> present."""
from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.controllers.deps import get_facade
from app.models.catalog import ADD_ON_CATALOG, ROOM_RATES
from app.models.booking_builder import BookingDirector
from app.models.errors import BookingValidationError
from app.models.facade import HotelBookingFacade
from app.views import schemas as s
from app.views.presenters import present_room

router = APIRouter(prefix="/api/v1", tags=["rooms & catalog"])


@router.get("/rooms", response_model=list[s.RoomOut])
def list_rooms(facade: HotelBookingFacade = Depends(get_facade)):
    return [present_room(r) for r in facade.list_rooms()]


@router.get("/rooms/availability", response_model=s.AvailabilityOut)
def availability(room_type: Literal["single", "double", "suite"], check_in: date, check_out: date,
                 facade: HotelBookingFacade = Depends(get_facade)):
    if check_out <= check_in:
        raise BookingValidationError("check_out must be after check_in")
    rooms = facade.check_availability(room_type, check_in, check_out)
    return s.AvailabilityOut(room_type=room_type, check_in=check_in, check_out=check_out,
                             available_count=len(rooms), rooms=[present_room(r) for r in rooms])


@router.get("/catalog")
def catalog():
    """Static data a frontend needs to render the booking form."""
    return {"room_rates": ROOM_RATES, "add_ons": ADD_ON_CATALOG, "packages": BookingDirector.PACKAGES,
            "payment_methods": ["cash_on_delivery", "card", "online"]}
