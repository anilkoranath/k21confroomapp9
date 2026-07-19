from flask import Blueprint, request, jsonify
from extensions import db
from models import ConferenceRoom, Booking
from datetime import datetime, time, timedelta

rooms_bp = Blueprint('rooms', __name__)

BUSINESS_START_HOUR = 9
BUSINESS_END_HOUR = 17

@rooms_bp.route('/rooms', methods=['GET'])
def get_rooms():
    rooms = ConferenceRoom.query.all()
    return jsonify({'data': [r.to_dict() for r in rooms], 'error': None, 'status': 200})

@rooms_bp.route('/rooms/<int:room_id>', methods=['GET'])
def get_room(room_id):
    room = ConferenceRoom.query.get(room_id)
    if not room:
        return jsonify({'data': None, 'error': 'Room not found', 'status': 404}), 404
    return jsonify({'data': room.to_dict(), 'error': None, 'status': 200})

@rooms_bp.route('/rooms/<int:room_id>/availability', methods=['GET'])
def get_availability(room_id):
    """
    Returns a room's booked time slots, optionally filtered by date.
    Optional query param: ?date=YYYY-MM-DD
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
    """
    Returns free (unbooked) time slots for a room on a given date,
    within business hours (09:00-17:00), sliced into fixed-size slots.
    Required query param: ?date=YYYY-MM-DD
    Optional query param: ?slot_minutes=30 (default 30)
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
