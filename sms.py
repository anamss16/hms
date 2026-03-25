"""
SMS Reminder Module (Stub Implementation).
Logs SMS events to database instead of sending real messages.
Replace with Twilio or similar API for production use.
"""
from database import get_db, close_db


def send_reminder(phone, message):
    """
    Stub: Log an SMS reminder to the database.
    In production, replace with Twilio API call.
    """
    db = get_db()
    try:
        db.execute(
            'INSERT INTO sms_logs (phone, message, status) VALUES (?, ?, ?)',
            (phone, message, 'logged')
        )
        db.commit()
        return True
    except Exception:
        db.rollback()
        return False
    finally:
        close_db(db)


def send_appointment_reminder(appointment_id):
    """
    Send an appointment reminder SMS (stub).
    Formats a reminder message and logs it.
    """
    db = get_db()
    try:
        appointment = db.execute('''
            SELECT a.*, p.name as patient_name, p.phone as patient_phone,
                   d.name as doctor_name
            FROM appointments a
            JOIN patients p ON a.patient_id = p.id
            JOIN doctors d ON a.doctor_id = d.id
            WHERE a.id = ?
        ''', (appointment_id,)).fetchone()

        if not appointment or not appointment['patient_phone']:
            return False

        message = (
            f"HMS Reminder: Hi {appointment['patient_name']}, "
            f"you have an appointment with Dr. {appointment['doctor_name']} "
            f"on {appointment['date']} at {appointment['time_slot']}. "
            f"Please arrive 15 minutes early."
        )

        close_db(db)
        success = send_reminder(appointment['patient_phone'], message)

        if success:
            db2 = get_db()
            db2.execute(
                'UPDATE appointments SET reminder_sent = 1 WHERE id = ?',
                (appointment_id,)
            )
            db2.commit()
            close_db(db2)

        return success
    except Exception:
        close_db(db)
        return False
