"""Static pricing catalog (Model layer reference data)."""
from __future__ import annotations

ROOM_RATES = {"single": 80.0, "double": 120.0, "suite": 250.0}

# pricing: "per_night" multiplies by nights, "flat" is charged once per stay.
ADD_ON_CATALOG = {
    "breakfast":      {"price": 12.0, "pricing": "per_night", "description": "Daily breakfast buffet"},
    "extra_bed":      {"price": 18.0, "pricing": "per_night", "description": "Rollaway bed"},
    "airport_pickup": {"price": 25.0, "pricing": "flat",      "description": "Airport transfer"},
    "late_checkout":  {"price": 20.0, "pricing": "flat",      "description": "Checkout until 4 PM"},
    "spa":            {"price": 60.0, "pricing": "flat",      "description": "Spa session"},
}


def add_on_cost(name: str, nights: int) -> float:
    item = ADD_ON_CATALOG[name]
    return item["price"] * (nights if item["pricing"] == "per_night" else 1)
