"""
[PATTERN: Builder] Step-by-step construction of a customised room booking.

WHY Builder: a booking has many optional/dependent parts (guest, room type, dates, add-ons,
requests). A telescoping constructor or a giant dict is error-prone. The Builder lets callers set
only what they need, in readable steps, and centralises validation + price calculation in build(),
so an invalid or half-built BookingDraft can never exist.

  Builder  : BookingBuilder  (fluent steps)
  Product  : BookingDraft    (immutable, validated, priced)
  Director : BookingDirector (reusable recipes such as "honeymoon" package)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional, Tuple

from app.models.catalog import ADD_ON_CATALOG, ROOM_RATES, add_on_cost
from app.models.errors import BookingValidationError

MAX_NIGHTS = 30


@dataclass(frozen=True)
class GuestDetails:
    name: str
    email: str
    phone: str


@dataclass(frozen=True)
class BookingDraft:
    """[Builder] The finished Product: immutable, validated and priced."""
    guest: GuestDetails
    room_type: str
    check_in: date
    check_out: date
    adults: int
    add_ons: Tuple[str, ...]
    special_requests: Optional[str]
    nights: int
    room_total: float
    add_on_costs: Dict[str, float]
    total_amount: float


class BookingBuilder:
    """[Builder] Fluent builder. Every step returns `self` so calls can be chained."""

    def __init__(self):
        self._guest: Optional[GuestDetails] = None
        self._room_type: Optional[str] = None
        self._check_in: Optional[date] = None
        self._check_out: Optional[date] = None
        self._adults = 1
        self._add_ons: List[str] = []
        self._special_requests: Optional[str] = None

    def for_guest(self, name: str, email: str, phone: str) -> "BookingBuilder":
        """[Builder] Step 1: guest details."""
        self._guest = GuestDetails(name.strip(), email.strip().lower(), phone.strip())
        return self

    def room_type(self, room_type: str) -> "BookingBuilder":
        """[Builder] Step 2: room category."""
        self._room_type = room_type
        return self

    def check_in(self, d: date) -> "BookingBuilder":
        """[Builder] Step 3: arrival date."""
        self._check_in = d
        return self

    def check_out(self, d: date) -> "BookingBuilder":
        """[Builder] Step 4: departure date."""
        self._check_out = d
        return self

    def adults(self, n: int) -> "BookingBuilder":
        """[Builder] Optional step: party size."""
        self._adults = n
        return self

    def add_service(self, name: str) -> "BookingBuilder":
        """[Builder] Optional step (repeatable): add-on service. Duplicates are ignored."""
        if name not in self._add_ons:
            self._add_ons.append(name)
        return self

    def special_requests(self, text: Optional[str]) -> "BookingBuilder":
        """[Builder] Optional step: free-text notes."""
        self._special_requests = text
        return self

    def build(self) -> BookingDraft:
        """[Builder] Final step: validate the whole configuration and compute the price."""
        if not self._guest or not all((self._guest.name, self._guest.email, self._guest.phone)):
            raise BookingValidationError("Guest name, email and phone are required")
        if self._room_type not in ROOM_RATES:
            raise BookingValidationError(f"room_type must be one of {sorted(ROOM_RATES)}")
        if not (self._check_in and self._check_out):
            raise BookingValidationError("check_in and check_out are required")
        if self._check_in < date.today():
            raise BookingValidationError("check_in cannot be in the past")
        nights = (self._check_out - self._check_in).days
        if nights < 1:
            raise BookingValidationError("check_out must be after check_in")
        if nights > MAX_NIGHTS:
            raise BookingValidationError(f"Maximum stay is {MAX_NIGHTS} nights")
        if not 1 <= self._adults <= 4:
            raise BookingValidationError("adults must be between 1 and 4")
        unknown = [a for a in self._add_ons if a not in ADD_ON_CATALOG]
        if unknown:
            raise BookingValidationError(f"Unknown add-on(s): {unknown}; valid: {sorted(ADD_ON_CATALOG)}")

        room_total = ROOM_RATES[self._room_type] * nights
        costs = {a: add_on_cost(a, nights) for a in self._add_ons}
        return BookingDraft(
            guest=self._guest, room_type=self._room_type, check_in=self._check_in,
            check_out=self._check_out, adults=self._adults, add_ons=tuple(self._add_ons),
            special_requests=self._special_requests, nights=nights, room_total=room_total,
            add_on_costs=costs, total_amount=round(room_total + sum(costs.values()), 2),
        )


class BookingDirector:
    """[Builder] Director: encapsulates common build recipes so clients don't repeat them."""

    PACKAGES = {
        "honeymoon": ["breakfast", "spa", "late_checkout"],
        "business": ["breakfast", "airport_pickup"],
    }

    @classmethod
    def apply_package(cls, package: str, builder: BookingBuilder) -> BookingBuilder:
        for service in cls.PACKAGES[package]:
            builder.add_service(service)
        return builder
