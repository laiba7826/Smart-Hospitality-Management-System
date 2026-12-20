"""
CONTROLLER layer: booking endpoints.
Responsibilities: parse/validate HTTP input, drive the [Builder], call the single [Facade] method,
and return a presenter-built JSON response. No business rules live here.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.controllers.deps import get_facade, require_roles
from app.models.booking_builder import BookingBuilder, BookingDirector
from app.models.facade import HotelBookingFacade
from app.views import schemas as s
from app.views.presenters import present_action, present_booking

router = APIRouter(prefix="/api/v1/bookings", tags=["bookings"])


@router.post("", status_code=201, response_model=s.BookingActionOut)
def create_booking(body: s.BookingCreateRequest, facade: HotelBookingFacade = Depends(get_facade)):
    # [Builder] assemble the booking step by step; build() validates and prices it.
    builder = (BookingBuilder()
               .for_guest(body.guest.name, body.guest.email, body.guest.phone)
               .room_type(body.room_type)
               .check_in(body.check_in)
               .check_out(body.check_out)
               .adults(body.adults)
               .special_requests(body.special_requests))
    if body.package:                                  # [Builder] Director applies a canned recipe
        BookingDirector.apply_package(body.package, builder)
    for addon in body.add_ons:
        builder.add_service(addon)
    draft = builder.build()
    bundle = facade.create_booking(draft)             # [Facade]
    return present_action("Booking created; awaiting payment", bundle, facade.event_bus.published)


@router.get("/{booking_id}", response_model=s.BookingOut)
def get_booking(booking_id: int, facade: HotelBookingFacade = Depends(get_facade)):
    return present_booking(facade.get_booking(booking_id))


@router.patch("/{booking_id}", response_model=s.BookingActionOut)
def modify_booking(
    booking_id: int,
    body: s.BookingUpdateRequest,
    facade: HotelBookingFacade = Depends(get_facade),
    _: None = Depends(require_roles("receptionist", "admin")),
):
    """Modify a PENDING booking using the existing Builder validation."""
    current = facade.get_booking(booking_id)
    guest = body.guest or current.guest
    booking = current.booking
    builder = (BookingBuilder()
               .for_guest(guest.name, guest.email, guest.phone)
               .room_type(body.room_type or current.room.room_type)
               .check_in(body.check_in or booking.check_in_date)
               .check_out(body.check_out or booking.check_out_date)
               .adults(body.adults or booking.adults)
               .special_requests(
                   body.special_requests
                   if "special_requests" in body.model_fields_set
                   else booking.special_requests
               ))
    add_ons = body.add_ons if "add_ons" in body.model_fields_set else booking.add_ons
    for addon in add_ons:
        builder.add_service(addon)
    bundle = facade.modify_booking(booking_id, builder.build())
    return present_action("Booking updated", bundle, facade.event_bus.published)


@router.post("/{booking_id}/payments", response_model=s.BookingActionOut)
def pay(booking_id: int, body: s.PaymentRequest, facade: HotelBookingFacade = Depends(get_facade)):
    bundle = facade.pay_booking(booking_id, body.method, body.details())     # [Facade] -> [Strategy] + [State]
    return present_action("Booking confirmed", bundle, facade.event_bus.published)


@router.post("/{booking_id}/room-ready", response_model=s.BookingActionOut)
def room_ready(booking_id: int, facade: HotelBookingFacade = Depends(get_facade),
               _: None = Depends(require_roles("receptionist", "admin"))):
    bundle = facade.mark_room_ready(booking_id)
    return present_action("Room marked ready", bundle, facade.event_bus.published)


@router.post("/{booking_id}/check-in", response_model=s.BookingActionOut)
def check_in(booking_id: int, facade: HotelBookingFacade = Depends(get_facade),
             _: None = Depends(require_roles("receptionist", "admin"))):
    bundle = facade.check_in(booking_id)
    return present_action("Guest checked in", bundle, facade.event_bus.published)


@router.post("/{booking_id}/check-out", response_model=s.BookingActionOut)
def check_out(booking_id: int, facade: HotelBookingFacade = Depends(get_facade),
              _: None = Depends(require_roles("receptionist", "admin"))):
    bundle = facade.check_out(booking_id)
    return present_action("Guest checked out", bundle, facade.event_bus.published)


@router.post("/{booking_id}/cancel", response_model=s.BookingActionOut)
def cancel(booking_id: int, facade: HotelBookingFacade = Depends(get_facade)):
    bundle = facade.cancel_booking(booking_id)
    return present_action("Booking cancelled", bundle, facade.event_bus.published)


@router.get("/{booking_id}/notifications", response_model=list[s.NotificationOut])
def notifications(booking_id: int, facade: HotelBookingFacade = Depends(get_facade)):
    """[Observer] output: everything the email/SMS/in-app observers recorded for this booking."""
    return facade.get_notifications(booking_id)
