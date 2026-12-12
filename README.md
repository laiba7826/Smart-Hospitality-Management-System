<<<<<<< HEAD
# Smart Hospitality Management System (FastAPI + SQLite)

MVC backend demonstrating five design patterns: **Strategy, Observer, Builder, Facade, State**.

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
  controllers/   HTTP: routing, input validation, call Facade, return JSON (deps.py wires it)
  views/         schemas.py = API contract (request/response models), presenters.py = domain -> JSON
  database.py, main.py
```
Dependency direction: controllers -> views + models. Models never import controllers/views.

## How each pattern works here

| Pattern | Where | What happens |
|---|---|---|
| **Strategy** | `payment_strategies.py` | `PaymentProcessor` is handed a `PaymentStrategy` chosen from `method`. Card = Luhn/expiry/CVV check + charge; Online = provider+token; COD = no charge now, cash is collected (settled) at check-in. Same `validate/pay/refund` interface, so the Facade has zero `if method == ...` code. |
| **Observer** | `observers.py` | `BookingEventSubject.notify(event)` fans out to subscribers. Email & in-app subscribe to all events; SMS only to `booking_confirmed`, `room_ready`, `booking_cancelled`. Messages are stored in `notifications` (GET `/bookings/{id}/notifications`). |
| **Builder** | `booking_builder.py` | Controller chains `for_guest().room_type().check_in().check_out().add_service()...build()`. `build()` validates (dates, add-ons, party size) and prices the stay into an immutable `BookingDraft`. `BookingDirector` applies reusable add-on packages (`honeymoon`, `business`). |
| **Facade** | `facade.py` | Controllers call one method (`pay_booking`, `check_in`, ...). Inside: availability/allocation, persistence, Strategy execution, State transition and Observer publishing, all in one DB transaction (any error rolls everything back, including notifications). |
| **State** | `booking_state.py` | `Booking` delegates `confirm/mark_room_ready/check_in/check_out/cancel` to its current state object. Illegal moves raise `BookingStateError` -> HTTP 409. State-specific rules: only PENDING accepts payment; check-in needs room ready; check-out needs full payment; no cancel after check-in. Cancelled/Checked-out are terminal. |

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
| POST | `/bookings` | create (Builder) -> `PENDING` |
| GET | `/bookings/{id}` | booking incl. `allowed_actions` for the UI |
| POST | `/bookings/{id}/payments` | body `{method: cash_on_delivery\|card\|online, ...}` |
| POST | `/bookings/{id}/room-ready` \| `/check-in` \| `/check-out` \| `/cancel` | lifecycle actions |
| GET | `/bookings/{id}/notifications` | what the observers sent |

Errors share one shape: `{"error": {"type", "message"}}` with 402 (payment declined), 404, 409 (illegal state /
no availability), 422 (validation).

Demo magic values: card numbers ending `0002` are declined; online token `fail` is declined.

## Simplifications (production notes)
* Payment gateways, email and SMS are simulated. Replace the strategy `pay()` bodies and `_PersistingNotifier.update()`.
* No auth; add a dependency on the routers for guest/staff roles (room-ready/check-in/out are staff actions).
* Check-in is not date-restricted so the demo can run in one sitting. PENDING bookings hold a room until paid or cancelled; add an expiry job if needed.
* Allocation is race-safe enough for SQLite demos; for PostgreSQL use `SELECT ... FOR UPDATE` or an exclusion constraint.
=======
# Smart-Hospitality-Management-System
Smart Hospitality Management System is a full-stack application for managing room bookings, customers, payments, and notifications. It follows MVC architecture and implements five design patterns: Strategy, Observer, Builder, Facade, and State, ensuring flexibility, modularity, and maintainability.
>>>>>>> 5475f05d4035eccf8ec4b2cb52391c9b1bb9d2f5
