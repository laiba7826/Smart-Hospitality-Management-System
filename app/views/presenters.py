"""
VIEW layer, part 2: presenters.
Convert domain objects (Booking/Guest/Room) into the response schemas. Controllers never build JSON by
hand, and domain classes never know about JSON.
"""
from __future__ import annotations

from typing import List

from app.models.catalog import add_on_cost
from app.models.facade import BookingBundle
from app.models.entities import Room
from app.views import schemas as s


def present_room(r: Room) -> s.RoomOut:
    return s.RoomOut(id=r.id, number=r.number, room_type=r.room_type,
                     price_per_night=r.price_per_night, status=r.status,
                     amenities=r.amenities, assigned_staff_id=r.assigned_staff_id)


def present_booking(bundle: BookingBundle) -> s.BookingOut:
    b, g, r = bundle.booking, bundle.guest, bundle.room
    nights = (b.check_out_date - b.check_in_date).days
    costs = {a: add_on_cost(a, nights) for a in b.add_ons}
    return s.BookingOut(
        id=b.id, state=b.state_name, allowed_actions=b.allowed_actions(),
        guest=s.GuestOut(id=g.id, name=g.name, email=g.email, phone=g.phone),
        room=present_room(r),
        check_in=b.check_in_date, check_out=b.check_out_date, adults=b.adults, add_ons=b.add_ons,
        special_requests=b.special_requests, room_ready=b.room_ready,
        pricing=s.PricingOut(nights=nights, room_total=r.price_per_night * nights, add_ons=costs,
                             add_ons_total=sum(costs.values()), surcharge=b.surcharge_amount,
                             tax=b.tax_amount, rule=b.pricing_rule, total=b.total_amount),
        payment=s.PaymentOut(method=b.payment_method, status=b.payment_status, reference=b.payment_reference),
        created_at=b.created_at,
    )


def present_action(message: str, bundle: BookingBundle, events: List) -> s.BookingActionOut:
    return s.BookingActionOut(message=message, booking=present_booking(bundle),
                              events_published=[e.type.value for e in events])
