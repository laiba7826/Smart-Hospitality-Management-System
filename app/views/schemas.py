"""
VIEW layer, part 1: the API contract.
Pydantic models define exactly what a frontend sends (requests) and receives (responses).
They are also what FastAPI turns into the OpenAPI docs at /docs.
"""
from __future__ import annotations

from datetime import date
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


# ------------------------------------------------------------------ requests
class GuestIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(pattern=EMAIL_RE)
    phone: str = Field(min_length=7, max_length=20)


class BookingCreateRequest(BaseModel):
    guest: GuestIn
    room_type: Literal["single", "double", "suite"]
    check_in: date
    check_out: date
    adults: int = Field(1, ge=1, le=4)
    add_ons: List[str] = []
    special_requests: Optional[str] = Field(None, max_length=500)
    package: Optional[Literal["honeymoon", "business"]] = None     # applied via the Builder's Director


class PaymentRequest(BaseModel):
    """One flat shape for all methods; the chosen Strategy validates the fields it needs."""
    method: Literal["cash_on_delivery", "card", "online"]
    card_number: Optional[str] = None
    card_holder: Optional[str] = None
    expiry: Optional[str] = None          # MM/YY
    cvv: Optional[str] = None
    provider: Optional[str] = None        # online: paypal | stripe | jazzcash | easypaisa
    token: Optional[str] = None           # online: provider-issued token

    def details(self) -> dict:
        return self.model_dump(exclude={"method"}, exclude_none=True)


# ------------------------------------------------------------------ responses
class GuestOut(BaseModel):
    id: int
    name: str
    email: str
    phone: str


class RoomOut(BaseModel):
    id: int
    number: str
    room_type: str
    price_per_night: float


class PricingOut(BaseModel):
    nights: int
    room_total: float
    add_ons: Dict[str, float]
    add_ons_total: float
    total: float


class PaymentOut(BaseModel):
    method: Optional[str]
    status: str
    reference: Optional[str]


class BookingOut(BaseModel):
    id: int
    state: str
    allowed_actions: List[str]      # lets the UI enable/disable buttons without hard-coding rules
    guest: GuestOut
    room: RoomOut
    check_in: date
    check_out: date
    adults: int
    add_ons: List[str]
    special_requests: Optional[str]
    room_ready: bool
    pricing: PricingOut
    payment: PaymentOut
    created_at: str


class BookingActionOut(BaseModel):
    message: str
    booking: BookingOut
    events_published: List[str]


class NotificationOut(BaseModel):
    id: int
    booking_id: int
    event: str
    channel: str
    recipient: str
    message: str
    created_at: str


class AvailabilityOut(BaseModel):
    room_type: str
    check_in: date
    check_out: date
    available_count: int
    rooms: List[RoomOut]


class ErrorBody(BaseModel):
    type: str
    message: str
    details: Optional[list] = None


class ErrorOut(BaseModel):
    error: ErrorBody
