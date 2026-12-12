"""End-to-end flows over HTTP. Each test names the pattern(s) it exercises."""
import pytest

from tests.conftest import PAYMENTS

API = "/api/v1"


def create(client, payload):
    r = client.post(f"{API}/bookings", json=payload)
    assert r.status_code == 201, r.text
    return r.json()["booking"]


@pytest.mark.parametrize("method", ["cash_on_delivery", "card", "online"])
def test_full_lifecycle_for_each_payment_method(client, booking_payload, method):
    """[Strategy x3] + [State] PENDING->CONFIRMED->CHECKED_IN->CHECKED_OUT + [Observer] events + [Facade]."""
    b = create(client, booking_payload())
    bid = b["id"]
    assert b["state"] == "PENDING" and b["payment"]["status"] == "UNPAID"
    assert b["pricing"]["total"] == 3 * 120 + 3 * 12            # [Builder] priced the stay

    r = client.post(f"{API}/bookings/{bid}/payments", json=PAYMENTS[method]).json()
    assert r["booking"]["state"] == "CONFIRMED"
    if method == "cash_on_delivery":
        assert r["booking"]["payment"]["status"] == "PENDING_COLLECTION"
        assert r["events_published"] == ["booking_confirmed"]     # no money moved yet
    else:
        assert r["booking"]["payment"]["status"] == "PAID"
        assert r["events_published"] == ["payment_received", "booking_confirmed"]

    # check-in is blocked until housekeeping marks the room ready ([State] guard)
    assert client.post(f"{API}/bookings/{bid}/check-in").status_code == 409
    assert client.post(f"{API}/bookings/{bid}/room-ready").json()["events_published"] == ["room_ready"]

    r = client.post(f"{API}/bookings/{bid}/check-in").json()
    assert r["booking"]["state"] == "CHECKED_IN"
    assert r["booking"]["payment"]["status"] == "PAID"           # COD cash settled at check-in
    if method == "cash_on_delivery":
        assert r["events_published"] == ["payment_received", "checked_in"]

    r = client.post(f"{API}/bookings/{bid}/check-out").json()
    assert r["booking"]["state"] == "CHECKED_OUT"
    assert r["booking"]["allowed_actions"] == []

    # [Observer] email + in_app got every event; SMS only the subset it subscribed to
    notes = client.get(f"{API}/bookings/{bid}/notifications").json()
    by_channel = {}
    for n in notes:
        by_channel.setdefault(n["channel"], []).append(n["event"])
    assert set(by_channel["email"]) == set(by_channel["in_app"])
    assert set(by_channel["sms"]) == {"booking_confirmed", "room_ready"}
    assert "checked_out" in by_channel["email"] and "checked_out" not in by_channel["sms"]


def test_invalid_transitions_are_rejected(client, booking_payload):
    """[State] illegal moves raise 409 and leave the booking unchanged."""
    bid = create(client, booking_payload())["id"]
    for action in ("check-in", "check-out", "room-ready"):
        assert client.post(f"{API}/bookings/{bid}/{action}").status_code == 409
    client.post(f"{API}/bookings/{bid}/payments", json=PAYMENTS["card"])
    assert client.post(f"{API}/bookings/{bid}/payments", json=PAYMENTS["card"]).status_code == 409  # already paid
    client.post(f"{API}/bookings/{bid}/room-ready")
    client.post(f"{API}/bookings/{bid}/check-in")
    assert client.post(f"{API}/bookings/{bid}/cancel").status_code == 409      # no cancel after check-in
    assert client.get(f"{API}/bookings/{bid}").json()["state"] == "CHECKED_IN"


def test_cancel_pending_and_confirmed_with_refund(client, booking_payload):
    """[State] cancellation from PENDING / CONFIRMED + [Strategy] refund + [Observer] cancelled event."""
    pending = create(client, booking_payload())["id"]
    r = client.post(f"{API}/bookings/{pending}/cancel").json()
    assert r["booking"]["state"] == "CANCELLED" and r["booking"]["payment"]["status"] == "UNPAID"

    confirmed = create(client, booking_payload())["id"]
    client.post(f"{API}/bookings/{confirmed}/payments", json=PAYMENTS["online"])
    r = client.post(f"{API}/bookings/{confirmed}/cancel").json()
    assert r["booking"]["state"] == "CANCELLED" and r["booking"]["payment"]["status"] == "REFUNDED"
    assert client.post(f"{API}/bookings/{confirmed}/cancel").status_code == 409   # terminal state
    msgs = [n["message"] for n in client.get(f"{API}/bookings/{confirmed}/notifications").json()]
    assert any("refunded" in m.lower() for m in msgs)


def test_payment_failures_do_not_change_state(client, booking_payload):
    """[Strategy] declines/validation errors leave the booking PENDING (transaction rolled back)."""
    bid = create(client, booking_payload())["id"]
    declined = dict(PAYMENTS["card"], card_number="4000 0000 0000 0002")
    assert client.post(f"{API}/bookings/{bid}/payments", json=declined).status_code == 402
    assert client.post(f"{API}/bookings/{bid}/payments", json=dict(PAYMENTS["card"], card_number="1234")).status_code == 422
    assert client.post(f"{API}/bookings/{bid}/payments", json=dict(PAYMENTS["online"], token="fail")).status_code == 402
    assert client.post(f"{API}/bookings/{bid}/payments", json=dict(PAYMENTS["online"], provider="x")).status_code == 422
    b = client.get(f"{API}/bookings/{bid}").json()
    assert b["state"] == "PENDING" and b["payment"]["status"] == "UNPAID"
    assert client.get(f"{API}/bookings/{bid}/notifications").json() == []


def test_builder_validation_and_director_package(client, booking_payload):
    """[Builder] rejects bad input; Director package adds its add-ons."""
    assert client.post(f"{API}/bookings", json=booking_payload(add_ons=["jetski"])).status_code == 422
    p = booking_payload()
    p["check_out"] = p["check_in"]
    assert client.post(f"{API}/bookings", json=p).status_code == 422
    b = create(client, booking_payload(package="honeymoon", add_ons=["breakfast"]))   # breakfast de-duplicated
    assert b["add_ons"] == ["breakfast", "spa", "late_checkout"]
    assert b["pricing"]["total"] == 360 + 36 + 60 + 20


def test_availability_and_allocation(client, booking_payload):
    """[Facade] allocation: only 2 suites exist; the third booking fails, then cancelling frees one."""
    ids = [create(client, booking_payload(room_type="suite"))["id"] for _ in range(2)]
    p = booking_payload(room_type="suite")
    assert client.post(f"{API}/bookings", json=p).status_code == 409
    q = {"room_type": "suite", "check_in": p["check_in"], "check_out": p["check_out"]}
    assert client.get(f"{API}/rooms/availability", params=q).json()["available_count"] == 0
    client.post(f"{API}/bookings/{ids[0]}/cancel")
    assert client.get(f"{API}/rooms/availability", params=q).json()["available_count"] == 1
    assert client.get(f"{API}/bookings/999").status_code == 404
