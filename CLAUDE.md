# Conference Room Booking System

## Project Overview
A REST API for booking shared conference rooms inside an organization. Employees
look up rooms (`/rooms`), check what's booked or still free on a given day
(`/rooms/<id>/availability`, `/rooms/<id>/available-slots`), and create,
reschedule, or cancel meetings (`/bookings`). The server enforces one core rule:
a room can't be double-booked — every write path (`create_booking`,
`reschedule_booking`) checks the requested time window against existing
`scheduled` bookings via `utils/conflict.check_overlap()` and rejects
overlapping requests with `409 Conflict`. There is no frontend or auth layer
yet — it's a pure JSON API (Flask + SQLite), consumed directly via HTTP
(curl, Postman, or a future client app). Sample data (5 rooms, 10 employees,
20 bookings) is loaded via `db/seed_data.py`.

**Example usage (end-to-end booking flow):**
```bash
# 1. See what's still open in Quantum Room (id=2) on a given day
curl "http://127.0.0.1:5000/rooms/2/available-slots?date=2026-07-20"

# 2. Book a free 30-minute slot
curl -X POST http://127.0.0.1:5000/bookings \
  -H "Content-Type: application/json" \
  -d '{"room_id": 2, "organizer_id": 1, "start_time": "2026-07-20T10:00:00", "end_time": "2026-07-20T10:30:00", "meeting_title": "1:1"}'

# 3. Confirm it's on the room's schedule
curl "http://127.0.0.1:5000/rooms/2/availability?date=2026-07-20"
```

## Tech Stack
- Language: Python 3.11
- Framework: Flask 3.0
- ORM: Flask-SQLAlchemy 3.1
- Database: SQLite (db/bookings.db)

## Coding Conventions
- **Blueprint-per-resource**: each resource gets its own `Blueprint` in `routes/`
  (`rooms_bp`, `bookings_bp`), registered once in `app.py`'s `create_app()`.
  Add new resources the same way rather than growing `app.py` directly.
- **Uniform response envelope**: every route — success or error — returns
  `jsonify({'data': ..., 'error': ..., 'status': <int>})`, where `status`
  mirrors the actual HTTP status code returned alongside it. Keep new routes
  consistent with this shape so clients can rely on it.
- **Naming**: SQLAlchemy models are `PascalCase` singular (`ConferenceRoom`,
  `Employee`, `Booking`) with explicit `__tablename__` set to `snake_case`
  plural (`conference_rooms`, `employees`, `bookings`); functions and
  variables are `snake_case`.
- **Thin routes, logic in `utils/`**: cross-cutting business logic (like
  overlap detection in `utils/conflict.check_overlap()`) is factored out of
  route handlers rather than inlined, so it can be reused across
  `create_booking` and `reschedule_booking`.
- **Fail fast, cheapest checks first**: route handlers validate in order —
  missing fields → malformed data (e.g. bad ISO 8601 datetime) → business
  rules (e.g. `end_time <= start_time`, slot conflicts) — returning on the
  first failure before touching the database.
- **Models own their serialization**: every model implements `to_dict()`
  rather than letting routes format fields ad hoc or pass ORM objects
  straight to `jsonify()`.

## Do Not Touch
- **`Booking.status` soft-delete convention** — `DELETE /bookings/<id>`
  (`cancel_booking` in `routes/bookings.py`) sets `status='cancelled'`; it
  does not delete the row. `utils/conflict.check_overlap()`,
  `get_availability()`, and `get_available_slots()` all filter on
  `Booking.status == 'scheduled'` to determine room occupancy. If
  `cancel_booking` is ever changed to hard-delete the row, that's fine for
  those three read paths, but it silently destroys booking history/audit
  trail that nothing currently backs up elsewhere — don't make that change
  without an explicit decision to drop history.

## Useful Context
- **Default business hours (09:00–17:00) don't overlap the seeded demo
  data.** `BUSINESS_START_HOUR`/`BUSINESS_END_HOUR` in `routes/rooms.py`
  bound `get_available_slots()` to 9am–5pm, but `db/seed_data.py` books all
  20 sample meetings in the evening (18:00–21:30). Querying
  `available-slots` against the original seed dates will always show the
  full business day as free — that's expected, not a bug. To see a slot
  actually excluded, book something yourself within 09:00–17:00 first (see
  the example above).
- **`.env.example` exists but isn't wired up.** `app.py` hardcodes the
  SQLite URI, `SECRET_KEY`, and debug behavior directly in `create_app()` —
  it never loads `.env` or reads `FLASK_ENV`/`FLASK_DEBUG` from the
  environment (no `python-dotenv`, no `os.environ.get()` calls). Editing
  `.env` currently has zero effect; if env-based config is wanted, someone
  still needs to add the loading logic.
