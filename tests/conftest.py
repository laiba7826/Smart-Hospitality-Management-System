from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Fresh SQLite file per test so room inventory is always full."""
    monkeypatch.setenv("HOTEL_DB_PATH", str(tmp_path / "test_hotel.db"))
    from app.main import app
    with TestClient(app) as c:      # `with` runs the lifespan -> init_db()
        yield c


@pytest.fixture
def booking_payload():
    # Next Monday so the default 3-night stay never touches Friday/Saturday weekend pricing.
    today = date.today()
    days_ahead = (7 - today.weekday()) % 7 or 7
    check_in = today + timedelta(days=days_ahead)

    def make(**overrides):
        p = {"guest": {"name": "Ayesha Khan", "email": "ayesha@example.com", "phone": "+923001234567"},
             "room_type": "double", "check_in": check_in.isoformat(),
             "check_out": (check_in + timedelta(days=3)).isoformat(), "adults": 2, "add_ons": ["breakfast"]}
        p.update(overrides)
        return p
    return make


PAYMENTS = {
    "cash_on_delivery": {"method": "cash_on_delivery"},
    "card": {"method": "card", "card_number": "4242 4242 4242 4242", "card_holder": "Ayesha Khan",
             "expiry": "12/40", "cvv": "123"},
    "online": {"method": "online", "provider": "easypaisa", "token": "tok_abc123"},
}
