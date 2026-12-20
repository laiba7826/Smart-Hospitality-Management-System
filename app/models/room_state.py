"""
[PATTERN: State] Room lifecycle.

AVAILABLE -> RESERVED -> OCCUPIED -> NEEDS_CLEANING -> AVAILABLE

Each concrete state owns the transitions it permits. The Room entity delegates to
the current state, so callers never branch on status strings.
"""
from __future__ import annotations

from abc import ABC
from typing import TYPE_CHECKING

from app.models.errors import RoomStateError

if TYPE_CHECKING:
    from app.models.entities import Room


class RoomState(ABC):
    name = "ABSTRACT"

    def _illegal(self, action: str) -> RoomStateError:
        return RoomStateError(f"Cannot {action} a room that is {self.name}")

    def reserve(self, room: "Room") -> None:
        raise self._illegal("reserve")

    def occupy(self, room: "Room") -> None:
        raise self._illegal("occupy")

    def needs_cleaning(self, room: "Room") -> None:
        raise self._illegal("mark as needing cleaning")

    def make_available(self, room: "Room") -> None:
        raise self._illegal("make available")


class AvailableState(RoomState):
    name = "AVAILABLE"

    def reserve(self, room):
        room._transition_to(RESERVED)


class ReservedState(RoomState):
    name = "RESERVED"

    def occupy(self, room):
        room._transition_to(OCCUPIED)

    def make_available(self, room):
        room._transition_to(AVAILABLE)


class OccupiedState(RoomState):
    name = "OCCUPIED"

    def needs_cleaning(self, room):
        room._transition_to(NEEDS_CLEANING)


class NeedsCleaningState(RoomState):
    name = "NEEDS_CLEANING"

    def make_available(self, room):
        room._transition_to(AVAILABLE)


AVAILABLE = AvailableState()
RESERVED = ReservedState()
OCCUPIED = OccupiedState()
NEEDS_CLEANING = NeedsCleaningState()

_BY_NAME = {
    state.name: state
    for state in (AVAILABLE, RESERVED, OCCUPIED, NEEDS_CLEANING)
}


def room_state_from_name(name: str) -> RoomState:
    try:
        return _BY_NAME[name]
    except KeyError:
        raise RoomStateError(f"Unknown room status '{name}'")
