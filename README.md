# Smart Hospitality Management System (FastAPI + SQLite)

MVC backend demonstrating the requested GoF patterns: **Strategy, Observer, Builder, Facade, State**.

## Run

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload          # API docs: http://127.0.0.1:8000/docs
python demo_flow.py                    # full lifecycle x 3 payment methods against the live server
pytest -q                              # automated end-to-end tests (fresh temp DB per test)
```
SQLite file `hotel.db` is created on first start (override with `HOTEL_DB_PATH`) and seeded with 8 rooms
(3 single, 3 double, 2 suite). Delete the file to reset.

## MVC layout

```
app/
  models/        DOMAIN + patterns (no HTTP knowledge)
    entities.py            Guest, Room, Booking (State context)
    booking_state.py       [State]    Pending/Confirmed/CheckedIn/CheckedOut/Cancelled
    payment_strategies.py  [Strategy] COD / Card / Online + PaymentProcessor context + factory
    observers.py           [Observer] Subject + Email/SMS/InApp observers
    booking_builder.py     [Builder]  BookingBuilder, BookingDraft, BookingDirector
    facade.py              [Facade]   HotelBookingFacade
    repositories.py, events.py, catalog.py, errors.py
  controllers/   HTTP input validation and Facade orchestration
  routes/        route compatibility modules used by main.py
  views/         schemas.py = API contract (request/response models), presenters.py = domain -> JSON
  database.py, main.py
```
The frontend uses `templates/` for HTML and `static/` for CSS/JavaScript. The FastAPI service
serves both from the same local origin.

## How each pattern works here

| Pattern | Where | What happens |
|---|---|---|
| **Strategy** | `payment_strategies.py` | `PaymentProcessor` is handed a `PaymentStrategy` chosen from `method`. Card = Luhn/expiry/CVV check + charge; Online = provider+token; COD = no charge now, cash is collected (settled) at check-in. Same `validate/pay/refund` interface, so the Facade has zero `if method == ...` code. |
| **Observer** | `observers.py` | `BookingEventSubject.notify(event)` fans out to subscribers. Email & in-app subscribe to all events; SMS only to `booking_confirmed`, `room_ready`, `booking_cancelled`. Messages are stored in `notifications` (GET `/bookings/{id}/notifications`). |
| **Builder** | `booking_builder.py` | Controller chains `for_guest().room_type().check_in().check_out().add_service()...build()`. `build()` validates (dates, add-ons, party size) and prices the stay into an immutable `BookingDraft`. `BookingDirector` applies reusable add-on packages (`honeymoon`, `business`). |
| **Facade** | `facade.py` | Controllers call one method (`pay_booking`, `check_in`, ...). Inside: availability/allocation, persistence, Strategy execution, State transition and Observer publishing, all in one DB transaction (any error rolls everything back, including notifications). |
| **State** | `booking_state.py` | `Booking` delegates `confirm/mark_room_ready/check_in/check_out/cancel` to its current state object. Illegal moves raise `BookingStateError` -> HTTP 409. State-specific rules: only PENDING accepts payment; check-in needs room ready; check-out needs full payment; no cancel after check-in. Cancelled/Checked-out are terminal. |
| **State (rooms)** | `room_state.py` | `Available -> Reserved -> Occupied -> Needs Cleaning -> Available` is persisted on each room. |
| **Strategy (pricing)** | `pricing_strategies.py` | Standard, weekend, and peak-occupancy rules share one pricing interface. Tax and surcharge rates are persisted and configurable. |

Pattern collaboration on `POST /bookings/{id}/payments` (card):
`Controller -> Facade.pay_booking -> State.can_accept_payment -> Strategy.pay -> Booking.confirm() (State: PENDING->CONFIRMED) -> Subject.notify(PAYMENT_RECEIVED, BOOKING_CONFIRMED) -> Email/SMS/InApp`.

## Lifecycle

```
PENDING --pay--> CONFIRMED --room-ready--> (room_ready=true) --check-in--> CHECKED_IN --check-out--> CHECKED_OUT
   \                \
    +--- cancel -----+--> CANCELLED (refund via the original Strategy)
```

## Endpoints (`/api/v1`)

| Method | Path | Purpose |
|---|---|---|
| GET | `/catalog`, `/rooms`, `/rooms/availability?room_type&check_in&check_out` | reference data |
| POST/PATCH/DELETE | `/rooms`, `/rooms/{id}` | Admin room CRUD |
| POST | `/rooms/{id}/cleaned` | Housekeeping completes cleaning |
| POST | `/bookings` | create (Builder) -> `PENDING` |
| GET | `/bookings/{id}` | booking incl. `allowed_actions` for the UI |
| PATCH | `/bookings/{id}` | modify a PENDING booking |
| POST | `/bookings/{id}/payments` | body `{method: cash_on_delivery\|card\|online, ...}` |
| POST | `/bookings/{id}/room-ready` \| `/check-in` \| `/check-out` \| `/cancel` | lifecycle actions |
| GET | `/bookings/{id}/notifications` | what the observers sent |
| GET/PATCH | `/guest-requests`, `/guest-requests/{id}` | reception request queue |
| GET/PATCH | `/pricing-rules`, `/pricing-rules/{rule}` | Admin pricing configuration |
| GET/POST/PATCH/DELETE | `/staff`, `/staff/{id}` | Admin staff management |
| GET | `/analytics` | occupancy, paid revenue, booking count, top room type |
| GET | `/housekeeping/notifications` | housekeeping observer queue |

Errors share one shape: `{"error": {"type", "message"}}` with 402 (payment declined), 404, 409 (illegal state /
no availability), 422 (validation).

Demo magic values: card numbers ending `0002` are declined; online token `fail` is declined.

## Frontend portals

* `/guest.html` — guest room browsing, booking history, notifications, printable receipts
* `/dashboard.html` — front desk booking, payment, lifecycle, and guest-request queue
* `/housekeeping.html` — rooms needing cleaning and mark-cleaned actions
* `/admin.html` — analytics, room/staff CRUD, and pricing-rule configuration

Role selection is persisted in `localStorage`. Sensitive APIs accept `X-User-Role`; missing
headers remain compatible with the local demo/tests, while supplied wrong roles receive HTTP 403.

## Simplifications (production notes)
* Payment gateways, email and SMS are simulated. Replace the strategy `pay()` bodies and `_PersistingNotifier.update()`.
* `X-User-Role` is a lightweight demo guard, not authentication. Replace it with real identity/tokens for production.
* Check-in is not date-restricted so the demo can run in one sitting. PENDING bookings hold a room until paid or cancelled; add an expiry job if needed.
* Allocation is race-safe enough for SQLite demos; for PostgreSQL use `SELECT ... FOR UPDATE` or an exclusion constraint.
