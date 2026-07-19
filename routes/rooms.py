from flask import Blueprint, request, jsonify
from extensions import db
from models import ConferenceRoom, Booking
from datetime import datetime, time, timedelta

rooms_bp = Blueprint('rooms', __name__)

BUSINESS_START_HOUR = 9
BUSINESS_END_HOUR = 17

@rooms_bp.route('/rooms', methods=['GET'])
def get_rooms():
    """List all conference rooms.

    Purpose:
        Returns every conference room in the system.

    Args:
        None.

    Returns:
        flask.Response: JSON body shaped as
        ``{'data': list[dict], 'error': str | None, 'status': int}``.
        ``data`` is a list of room dicts (see
        :meth:`models.ConferenceRoom.to_dict`). HTTP 200 on success.

    Examples:
        Example 1 - list all rooms::

            GET /rooms

        Example 2 - list all rooms (Python requests)::

            import requests
            requests.get("http://127.0.0.1:5000/rooms")

        Browser:
            http://127.0.0.1:5000/rooms

        cURL:
            curl http://127.0.0.1:5000/rooms
    """
    rooms = ConferenceRoom.query.all()
    return jsonify({'data': [r.to_dict() for r in rooms], 'error': None, 'status': 200})

@rooms_bp.route('/rooms/<int:room_id>', methods=['GET'])
def get_room(room_id):
    """Fetch a single conference room by ID.

    Purpose:
        Looks up one room record and returns its details, or a 404 error
        if no room exists with that ID.

    Args:
        room_id (int): Path param. Primary key of the room to fetch.

    Returns:
        flask.Response: JSON body shaped as
        ``{'data': dict | None, 'error': str | None, 'status': int}``.
        HTTP 200 with the room dict on success, or HTTP 404 with
        ``error='Room not found'`` if no such room exists.

    Examples:
        Example 1 - fetch room 1::

            GET /rooms/1

        Example 2 - fetch a room that doesn't exist (404)::

            GET /rooms/9999

        Browser:
            http://127.0.0.1:5000/rooms/1

        cURL:
            curl http://127.0.0.1:5000/rooms/1
    """
    room = ConferenceRoom.query.get(room_id)
    if not room:
        return jsonify({'data': None, 'error': 'Room not found', 'status': 404}), 404
    return jsonify({'data': room.to_dict(), 'error': None, 'status': 200})

@rooms_bp.route('/rooms/<int:room_id>/availability', methods=['GET'])
def get_availability(room_id):
    """List a room's booked (occupied) time slots.

    Purpose:
        Returns all ``scheduled`` bookings for a room, optionally
        restricted to a single calendar date. This is the inverse of
        :func:`get_available_slots` - it shows what's taken, not what's free.

    Args:
        room_id (int): Path param. ID of the conference room to inspect.
        date (str, optional): Query param, ``YYYY-MM-DD``. When given,
            only bookings starting on that calendar date are returned.

    Returns:
        flask.Response: JSON body shaped as
        ``{'data': list[dict], 'error': str | None, 'status': int}``.
        ``data`` is a list of booking dicts. HTTP 200 on success, or
        HTTP 400 if ``date`` is present but malformed.

    Examples:
        Example 1 - all scheduled bookings for room 1::

            GET /rooms/1/availability

        Example 2 - room 1's bookings on a specific date::

            GET /rooms/1/availability?date=2025-07-01

        Browser:
            http://127.0.0.1:5000/rooms/1/availability?date=2025-07-01

        cURL:
            curl "http://127.0.0.1:5000/rooms/1/availability?date=2025-07-01"
    """
    date_str = request.args.get('date', type=str)
    query = Booking.query.filter(
        Booking.room_id == room_id,
        Booking.status == 'scheduled'
    )
    if date_str:
        try:
            target_date = datetime.fromisoformat(date_str).date()
            query = query.filter(db.func.date(Booking.start_time) == target_date)
        except ValueError:
            return jsonify({'data': None, 'error': 'Invalid date format. Use YYYY-MM-DD.', 'status': 400}), 400
    bookings = query.all()
    return jsonify({'data': [b.to_dict() for b in bookings], 'error': None, 'status': 200})

@rooms_bp.route('/rooms/<int:room_id>/available-slots', methods=['GET'])
def get_available_slots(room_id):
    """List a room's free (unbooked) time slots for a given date.

    Purpose:
        Computes open time slots for a room within business hours
        (09:00-17:00) by slicing the business day into fixed-size
        increments and excluding any increment that overlaps a
        ``scheduled`` booking. This is the inverse of
        :func:`get_availability` - it shows what's free, not what's taken.

    Args:
        room_id (int): Path param. ID of the conference room to inspect.
        date (str): Query param (required), ``YYYY-MM-DD``. The calendar
            date to compute free slots for.
        slot_minutes (int, optional): Query param. Size of each slot in
            minutes. Defaults to ``30``. Must be a positive integer.

    Returns:
        flask.Response: JSON body shaped as
        ``{'data': list[dict], 'error': str | None, 'status': int}``.
        ``data`` is a list of ``{'start_time': str, 'end_time': str}``
        objects (ISO 8601) for each free slot. HTTP 200 on success.
        HTTP 404 if the room doesn't exist. HTTP 400 if ``date`` is
        missing/malformed or ``slot_minutes`` isn't a positive integer.

    Examples:
        Example 1 - default 30-minute slots for room 1::

            GET /rooms/1/available-slots?date=2025-07-01

        Example 2 - 60-minute slots for room 1::

            GET /rooms/1/available-slots?date=2025-07-01&slot_minutes=60

        Browser:
            http://127.0.0.1:5000/rooms/1/available-slots?date=2025-07-01

        cURL:
            curl "http://127.0.0.1:5000/rooms/1/available-slots?date=2025-07-01"
    """
    room = ConferenceRoom.query.get(room_id)
    if not room:
        return jsonify({'data': None, 'error': 'Room not found', 'status': 404}), 404

    date_str = request.args.get('date', type=str)
    if not date_str:
        return jsonify({'data': None, 'error': 'date query param is required (YYYY-MM-DD)', 'status': 400}), 400
    try:
        target_date = datetime.fromisoformat(date_str).date()
    except ValueError:
        return jsonify({'data': None, 'error': 'Invalid date format. Use YYYY-MM-DD.', 'status': 400}), 400

    slot_minutes = request.args.get('slot_minutes', default=30, type=int)
    if not slot_minutes or slot_minutes <= 0:
        return jsonify({'data': None, 'error': 'slot_minutes must be a positive integer', 'status': 400}), 400

    day_start = datetime.combine(target_date, time(BUSINESS_START_HOUR, 0))
    day_end = datetime.combine(target_date, time(BUSINESS_END_HOUR, 0))

    booked = Booking.query.filter(
        Booking.room_id == room_id,
        Booking.status == 'scheduled',
        Booking.start_time < day_end,
        Booking.end_time > day_start,
    ).order_by(Booking.start_time).all()

    step = timedelta(minutes=slot_minutes)
    free_slots = []
    cursor = day_start
    while cursor + step <= day_end:
        slot_end = cursor + step
        if not any(b.start_time < slot_end and b.end_time > cursor for b in booked):
            free_slots.append({'start_time': cursor.isoformat(), 'end_time': slot_end.isoformat()})
        cursor = slot_end

    return jsonify({'data': free_slots, 'error': None, 'status': 200})
