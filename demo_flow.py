"""
Runs the full lifecycle against a LIVE server for all three payment methods.

    uvicorn app.main:app            # terminal 1
    python demo_flow.py             # terminal 2   (optional: python demo_flow.py http://host:port)
"""
import json
import sys
from datetime import date, timedelta

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000") + "/api/v1"

PAYMENTS = {
    "cash_on_delivery": {"method": "cash_on_delivery"},
    "card": {"method": "card", "card_number": "4242424242424242", "card_holder": "Sara Ali",
             "expiry": "12/40", "cvv": "123"},
    "online": {"method": "online", "provider": "jazzcash", "token": "tok_demo"},
}


def step(client, title, method, path, **kw):
    r = client.request(method, BASE + path, **kw)
    body = r.json()
    summary = ""
    if isinstance(body, dict) and "booking" in body:
        b = body["booking"]
        summary = f"state={b['state']} payment={b['payment']['status']} events={body['events_published']}"
    print(f"  {title:<28} HTTP {r.status_code}  {summary}")
    return body


def main():
    start = date.today() + timedelta(days=10)
    with httpx.Client(timeout=10) as c:
        for method, payment in PAYMENTS.items():
            print(f"\n=== Lifecycle with payment method: {method} ===")
            payload = {"guest": {"name": "Sara Ali", "email": f"sara+{method}@example.com", "phone": "+923331234567"},
                       "room_type": "double", "check_in": start.isoformat(),
                       "check_out": (start + timedelta(days=2)).isoformat(), "adults": 2,
                       "add_ons": ["breakfast", "airport_pickup"]}
            bid = step(c, "1. create (Builder+Facade)", "POST", "/bookings", json=payload)["booking"]["id"]
            step(c, "2. pay (Strategy+State)", "POST", f"/bookings/{bid}/payments", json=payment)
            step(c, "3. check-in too early", "POST", f"/bookings/{bid}/check-in")      # expected 409
            step(c, "4. room ready (Observer)", "POST", f"/bookings/{bid}/room-ready")
            step(c, "5. check-in", "POST", f"/bookings/{bid}/check-in")
            step(c, "6. check-out", "POST", f"/bookings/{bid}/check-out")
            notes = c.get(f"{BASE}/bookings/{bid}/notifications").json()
            print(f"  notifications stored: {len(notes)}; sample: {json.dumps(notes[0]['message'])}")


if __name__ == "__main__":
    main()
