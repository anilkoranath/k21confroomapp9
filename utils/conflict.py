from models import Booking

def check_overlap(room_id, start_time, end_time, exclude_id=None):
    """Check whether a proposed booking slot overlaps existing bookings.

    Purpose:
        Determines whether a proposed ``[start_time, end_time)`` window for
        a room conflicts with any of that room's existing ``scheduled``
        bookings. Two bookings overlap when one starts before the other
        ends AND ends after the other starts. Strict less-than comparisons
        are used so back-to-back bookings (e.g. 09:00-09:30 followed by
        09:30-10:00) are correctly treated as non-overlapping.

    Args:
        room_id (int): ID of the conference room whose schedule to check.
        start_time (datetime.datetime): Proposed booking start.
        end_time (datetime.datetime): Proposed booking end.
        exclude_id (int, optional): Booking ID to ignore during the check
            (used when rescheduling a booking against its own old slot).
            Defaults to ``None``.

    Returns:
        bool: ``True`` if an overlap exists, ``False`` if the slot is free.

    Examples:
        Example 1 - checking a new booking for conflicts::

            from datetime import datetime
            check_overlap(
                room_id=1,
                start_time=datetime(2026, 7, 20, 10, 0),
                end_time=datetime(2026, 7, 20, 10, 30)
            )
            # False (slot is free)

        Example 2 - checking a reschedule, excluding the booking's own current slot::

            check_overlap(
                room_id=1,
                start_time=datetime(2026, 7, 21, 14, 0),
                end_time=datetime(2026, 7, 21, 14, 30),
                exclude_id=20
            )
            # False (slot is free, ignoring booking 20's existing reservation)

        Browser:
            Not applicable - this is an internal Python helper function,
            not an HTTP route. It's invoked indirectly by
            :func:`routes.bookings.create_booking` and
            :func:`routes.bookings.reschedule_booking`.

        cURL:
            Not applicable - this is an internal Python helper function,
            not an HTTP route. It's invoked indirectly by
            :func:`routes.bookings.create_booking` and
            :func:`routes.bookings.reschedule_booking`.
    """
    query = Booking.query.filter(
        Booking.room_id == room_id,
        Booking.status == 'scheduled',
        Booking.start_time < end_time,
        Booking.end_time > start_time,
    )
    if exclude_id:
        query = query.filter(Booking.id != exclude_id)
    return query.first() is not None
