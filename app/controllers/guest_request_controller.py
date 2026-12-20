"""Reception guest-request queue endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.controllers.deps import get_facade, require_roles
from app.models.facade import HotelBookingFacade
from app.views import schemas as s

router = APIRouter(prefix="/api/v1/guest-requests", tags=["guest requests"])


@router.get("", response_model=list[s.GuestRequestOut])
def list_guest_requests(facade: HotelBookingFacade = Depends(get_facade),
                        _: None = Depends(require_roles("receptionist", "admin"))):
    return facade.list_guest_requests()


@router.patch("/{request_id}", response_model=s.GuestRequestOut)
def update_guest_request(request_id: int, body: s.GuestRequestUpdateRequest,
                         facade: HotelBookingFacade = Depends(get_facade),
                         _: None = Depends(require_roles("receptionist", "admin"))):
    return facade.update_guest_request(request_id, body.status)
