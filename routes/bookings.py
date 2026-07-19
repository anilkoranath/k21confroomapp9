from flask import Blueprint, request, jsonify
from extensions import db
from models import Booking, ConferenceRoom, Employee
from utils.conflict import check_overlap
from datetime import datetime

bookings_bp = Blueprint('bookings', __name__)

@bookings_bp.route('/bookings', methods=['GET'])
def get_bookings():
    """List bookings, optionally filtered by room or organizer.

    Purpose:
        Returns every booking in the system, or a filtered subset when
        ``room_id`` and/or ``organizer_id`` query params are supplied.

    Args:
        room_id (int, optional): Query param. Only return bookings for this
            conference room's ID.
        organizer_id (int, optional): Query param. Only return bookings
            organized by this employee's ID.

    Returns:
        flask.Response: JSON body shaped as
        ``{'data': list[dict], 'error': str | None, 'status': int}``.
        ``data`` is a list of booking dicts (see :meth:`models.Booking.to_dict`).
        HTTP 200 on success.

    Examples:
        Example 1 - all bookings::

            GET /bookings

        Example 2 - bookings for room 1, organized by employee 3::

            GET /bookings?room_id=1&organizer_id=3

        Browser:
            http://127.0.0.1:5000/bookings?room_id=1

        cURL:
            curl "http://127.0.0.1:5000/bookings?room_id=1"
    """
    room_id = request.args.get('room_id', type=int)
    organizer_id = request.args.get('organizer_id', type=int)
    query = Booking.query
    if room_id:
        query = query.filter_by(room_id=room_id)
    if organizer_id:
        query = query.filter_by(organizer_id=organizer_id)
    bookings = query.all()
    return jsonify({'data': [b.to_dict() for b in bookings], 'error': None, 'status': 200})

@bookings_bp.route('/bookings/<int:booking_id>', methods=['GET'])
def get_booking(booking_id):
    """Fetch a single booking by ID.

    Purpose:
        Looks up one booking record and returns its details, or a 404
        error if no booking exists with that ID.

    Args:
        booking_id (int): Path param. Primary key of the booking to fetch.

    Returns:
        flask.Response: JSON body shaped as
        ``{'data': dict | None, 'error': str | None, 'status': int}``.
        HTTP 200 with the booking dict on success, or HTTP 404 with
        ``error='Booking not found'`` if no such booking exists.

    Examples:
        Example 1 - fetch booking 1::

            GET /bookings/1

        Example 2 - fetch a booking that doesn't exist (404)::

            GET /bookings/9999

        Browser:
            http://127.0.0.1:5000/bookings/1

        cURL:
            curl http://127.0.0.1:5000/bookings/1
    """
    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({'data': None, 'error': 'Booking not found', 'status': 404}), 404
    return jsonify({'data': booking.to_dict(), 'error': None, 'status': 200})

@bookings_bp.route('/bookings', methods=['POST'])
def create_booking():
    """Create a new booking for a room.

    Purpose:
        Validates the request body, checks the requested time slot against
        existing bookings for the room, and persists a new ``scheduled``
        booking if the slot is free.

    Args:
        room_id (int): JSON body field (required). ID of the conference room.
        organizer_id (int): JSON body field (required). ID of the employee
            organizing the meeting.
        start_time (str): JSON body field (required). ISO 8601 datetime,
            e.g. ``"2026-07-20T10:00:00"``.
        end_time (str): JSON body field (required). ISO 8601 datetime,
            must be after ``start_time``.
        meeting_title (str, optional): JSON body field. Defaults to ``''``.
        attendees (int, optional): JSON body field. Defaults to ``1``.

    Returns:
        flask.Response: JSON body shaped as
        ``{'data': dict | None, 'error': str | None, 'status': int}``.
        HTTP 201 with the created booking on success. HTTP 400 for missing
        fields, bad datetime format, or ``end_time <= start_time``.
        HTTP 409 if the slot conflicts with an existing booking.

    Examples:
        Example 1 - create a booking (Python requests)::

            import requests
            requests.post(
                "http://127.0.0.1:5000/bookings",
                json={
                    "room_id": 1,
                    "organizer_id": 1,
                    "start_time": "2026-07-20T10:00:00",
                    "end_time": "2026-07-20T10:30:00",
                    "meeting_title": "Sprint Planning",
                    "attendees": 4
                }
            )

        Example 2 - conflicting slot returns 409::

            POST /bookings
            {"room_id": 1, "organizer_id": 2,
             "start_time": "2026-07-20T10:00:00",
             "end_time": "2026-07-20T10:30:00"}

        Browser:
            Not applicable - browsers cannot send POST bodies via the
            address bar. Use curl or a REST client instead.

        cURL:
            curl -X POST http://127.0.0.1:5000/bookings \\
              -H "Content-Type: application/json" \\
              -d '{"room_id": 1, "organizer_id": 1, "start_time": "2026-07-20T10:00:00", "end_time": "2026-07-20T10:30:00", "meeting_title": "Sprint Planning", "attendees": 4}'
    """
    data = request.get_json()
    if not data:
        return jsonify({'data': None, 'error': 'No data provided', 'status': 400}), 400
    required = ['room_id', 'organizer_id', 'start_time', 'end_time']
    for field in required:
        if field not in data:
            return jsonify({'data': None, 'error': f'Missing field: {field}', 'status': 400}), 400
    try:
        start = datetime.fromisoformat(data['start_time'])
        end = datetime.fromisoformat(data['end_time'])
    except ValueError:
        return jsonify({'data': None, 'error': 'Invalid datetime format. Use ISO 8601.', 'status': 400}), 400
    if end <= start:
        return jsonify({'data': None, 'error': 'end_time must be after start_time', 'status': 400}), 400
    if check_overlap(data['room_id'], start, end):
        return jsonify({'data': None, 'error': 'Time slot conflicts with existing booking', 'status': 409}), 409
    booking = Booking(
        room_id=data['room_id'],
        organizer_id=data['organizer_id'],
        start_time=start,
        end_time=end,
        meeting_title=data.get('meeting_title', ''),
        attendees=data.get('attendees', 1),
        status='scheduled'
    )
    db.session.add(booking)
    db.session.commit()
    return jsonify({'data': booking.to_dict(), 'error': None, 'status': 201}), 201

@bookings_bp.route('/bookings/<int:booking_id>', methods=['PUT'])
def reschedule_booking(booking_id):
    """Reschedule an existing booking to a new time slot.

    Purpose:
        Updates the ``start_time`` and ``end_time`` of an existing booking,
        after validating the new slot doesn't conflict with any other
        scheduled booking for the same room.

    Args:
        booking_id (int): Path param. Primary key of the booking to reschedule.
        start_time (str): JSON body field (required). New ISO 8601 start datetime.
        end_time (str): JSON body field (required). New ISO 8601 end datetime,
            must be after ``start_time``.

    Returns:
        flask.Response: JSON body shaped as
        ``{'data': dict | None, 'error': str | None, 'status': int}``.
        HTTP 200 with the updated booking on success. HTTP 404 if the
        booking doesn't exist. HTTP 400 for missing/invalid data. HTTP 409
        if the new slot conflicts with another booking.

    Examples:
        Example 1 - move booking 20 to a new time::

            PUT /bookings/20
            {"start_time": "2026-07-21T14:00:00", "end_time": "2026-07-21T14:30:00"}

        Example 2 - rescheduling into an already-booked slot (409)::

            PUT /bookings/20
            {"start_time": "2026-07-20T10:00:00", "end_time": "2026-07-20T10:30:00"}

        Browser:
            Not applicable - browsers cannot send PUT requests via the
            address bar. Use curl or a REST client instead.

        cURL:
            curl -X PUT http://127.0.0.1:5000/bookings/20 \\
              -H "Content-Type: application/json" \\
              -d '{"start_time": "2026-07-21T14:00:00", "end_time": "2026-07-21T14:30:00"}'
    """
    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({'data': None, 'error': 'Booking not found', 'status': 404}), 404
    data = request.get_json()
    if not data:
        return jsonify({'data': None, 'error': 'No data provided', 'status': 400}), 400
    try:
        start = datetime.fromisoformat(data['start_time'])
        end = datetime.fromisoformat(data['end_time'])
    except ValueError:
        return jsonify({'data': None, 'error': 'Invalid datetime format. Use ISO 8601.', 'status': 400}), 400
    if end <= start:
        return jsonify({'data': None, 'error': 'end_time must be after start_time', 'status': 400}), 400
    if check_overlap(booking.room_id, start, end, exclude_id=booking_id):
        return jsonify({'data': None, 'error': 'New time slot conflicts with existing booking', 'status': 409}), 409
    booking.start_time = start
    booking.end_time = end
    db.session.commit()
    return jsonify({'data': booking.to_dict(), 'error': None, 'status': 200})

@bookings_bp.route('/bookings/<int:booking_id>', methods=['DELETE'])
def cancel_booking(booking_id):
    """Cancel a booking.

    Purpose:
        Performs a soft delete: sets the booking's ``status`` to
        ``'cancelled'`` rather than removing the row, so cancelled bookings
        remain visible in history via GET but are excluded from conflict
        checks and availability queries.

    Args:
        booking_id (int): Path param. Primary key of the booking to cancel.

    Returns:
        flask.Response: JSON body shaped as
        ``{'data': dict | None, 'error': str | None, 'status': int}``.
        HTTP 200 with the updated (cancelled) booking on success. HTTP 404
        if no booking exists with that ID.

    Examples:
        Example 1 - cancel booking 20::

            DELETE /bookings/20

        Example 2 - cancel a booking that doesn't exist (404)::

            DELETE /bookings/9999

        Browser:
            Not applicable - browsers cannot send DELETE requests via the
            address bar. Use curl or a REST client instead.

        cURL:
            curl -X DELETE http://127.0.0.1:5000/bookings/20
    """
    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({'data': None, 'error': 'Booking not found', 'status': 404}), 404
    booking.status = 'cancelled'
    db.session.commit()
    return jsonify({'data': booking.to_dict(), 'error': None, 'status': 200})
