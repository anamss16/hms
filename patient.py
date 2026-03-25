from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from database import get_db, close_db
from sms import send_reminder
from ai_engine import (check_symptoms, get_all_symptoms, predict_wait_time,
                        calculate_priority_score, analyze_report, recommend_followup)
import uuid
from datetime import date

patient_bp = Blueprint('patient', __name__, url_prefix='/patient')


def get_patient(db):
    """Get patient record for the current user."""
    return db.execute("SELECT * FROM patients WHERE user_id = ?", (current_user.id,)).fetchone()


TIME_SLOTS = [
    '09:00 AM', '09:30 AM', '10:00 AM', '10:30 AM', '11:00 AM', '11:30 AM',
    '12:00 PM', '12:30 PM', '02:00 PM', '02:30 PM', '03:00 PM', '03:30 PM',
    '04:00 PM', '04:30 PM', '05:00 PM'
]


# ─── Dashboard ────────────────────────────────────────────────────────────────
@patient_bp.route('/dashboard')
@login_required
def dashboard():
    db = get_db()
    patient = get_patient(db)
    upcoming = []
    total = 0
    total_prescriptions = 0
    follow_ups = []
    if patient:
        upcoming = db.execute("""
            SELECT a.*, d.name as doctor_name, d.specialization
            FROM appointments a JOIN doctors d ON a.doctor_id = d.id
            WHERE a.patient_id = ? AND a.status = 'scheduled' AND a.date >= date('now')
            ORDER BY a.date, a.time_slot
        """, (patient['id'],)).fetchall()
        total = db.execute("SELECT COUNT(*) as c FROM appointments WHERE patient_id = ?",
                           (patient['id'],)).fetchone()['c']
        total_prescriptions = db.execute("SELECT COUNT(*) as c FROM prescriptions WHERE patient_id = ?",
                                         (patient['id'],)).fetchone()['c']
        follow_ups = db.execute("""
            SELECT f.*, d.name as doctor_name, d.specialization
            FROM follow_up_recommendations f JOIN doctors d ON f.doctor_id = d.id
            WHERE f.patient_id = ? AND f.status = 'pending'
            ORDER BY f.recommended_date LIMIT 3
        """, (patient['id'],)).fetchall()
    close_db(db)
    return render_template('patient/dashboard.html', patient=patient, upcoming=upcoming,
                           total=total, total_prescriptions=total_prescriptions, follow_ups=follow_ups)


# ─── Doctors List ─────────────────────────────────────────────────────────────
@patient_bp.route('/doctors')
@login_required
def doctors():
    db = get_db()
    docs = db.execute("""
        SELECT d.*, h.name as hospital_name FROM doctors d
        LEFT JOIN hospitals h ON d.hospital_id = h.id
        WHERE d.available = 1 ORDER BY d.name
    """).fetchall()
    close_db(db)
    return render_template('patient/doctors.html', doctors=docs)


# ─── Book Appointment ─────────────────────────────────────────────────────────
@patient_bp.route('/book/<int:doctor_id>', methods=['GET', 'POST'])
@login_required
def book_appointment(doctor_id):
    db = get_db()
    patient = get_patient(db)
    doctor = db.execute("SELECT * FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
    if not patient or not doctor:
        flash('Invalid request.', 'danger')
        close_db(db)
        return redirect(url_for('patient.doctors'))

    # Get family members for booking
    family_members = db.execute("SELECT * FROM family_members WHERE patient_id = ?",
                                 (patient['id'],)).fetchall()
    suggested_slots = None
    selected_date = None

    if request.method == 'POST':
        appt_date = request.form['date']
        time_slot = request.form['time_slot']
        notes = request.form.get('notes', '')
        priority = request.form.get('priority', 'normal')
        family_member_id = request.form.get('family_member_id') or None

        # Check duplicate
        existing = db.execute(
            "SELECT id FROM appointments WHERE doctor_id = ? AND date = ? AND time_slot = ? AND status = 'scheduled'",
            (doctor_id, appt_date, time_slot)
        ).fetchone()

        if existing:
            # Smart suggestions
            booked = [r['time_slot'] for r in db.execute(
                "SELECT time_slot FROM appointments WHERE doctor_id = ? AND date = ? AND status = 'scheduled'",
                (doctor_id, appt_date)
            ).fetchall()]
            suggested_slots = [s for s in TIME_SLOTS if s not in booked][:5]
            selected_date = appt_date
            flash(f'Slot {time_slot} is already booked. Choose from suggestions below.', 'warning')
        else:
            room_id = f"hms-{uuid.uuid4().hex[:10]}"
            db.execute("""
                INSERT INTO appointments (patient_id, doctor_id, family_member_id, date, time_slot, notes, priority, video_room_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (patient['id'], doctor_id, family_member_id, appt_date, time_slot, notes, priority, room_id))

            # Create queue entry
            queue_pos = db.execute(
                "SELECT COUNT(*) as c FROM appointments WHERE doctor_id = ? AND date = ? AND status = 'scheduled'",
                (doctor_id, appt_date)
            ).fetchone()['c']
            hospital = db.execute("SELECT hospital_id FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
            wait = predict_wait_time(queue_pos, priority=priority)
            try:
                chronic = patient['chronic_conditions']
            except (IndexError, KeyError):
                chronic = None
            priority_score = calculate_priority_score(priority, patient['age'], chronic)
            db.execute("""
                INSERT INTO queue_entries (hospital_id, doctor_id, patient_id, position, priority_score, estimated_wait)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (hospital['hospital_id'] if hospital else None, doctor_id, patient['id'], queue_pos, priority_score, wait))

            # Health record
            fm_name = ''
            if family_member_id:
                fm = db.execute("SELECT name FROM family_members WHERE id = ?", (family_member_id,)).fetchone()
                fm_name = f" for {fm['name']}" if fm else ''
            db.execute("""
                INSERT INTO health_records (patient_id, doctor_id, record_type, description)
                VALUES (?, ?, 'appointment', ?)
            """, (patient['id'], doctor_id,
                  f"Appointment booked with Dr. {doctor['name']} ({doctor['specialization']}) on {appt_date} at {time_slot}{fm_name}"))

            # SMS stub
            send_reminder(patient['phone'] or '0000000000',
                          f"HMS Reminder: Appointment with Dr. {doctor['name']} on {appt_date} at {time_slot}.")

            db.commit()
            close_db(db)
            flash('Appointment booked successfully!', 'success')
            return redirect(url_for('patient.appointments'))

    close_db(db)
    return render_template('patient/book_appointment.html', doctor=doctor, time_slots=TIME_SLOTS,
                           suggested_slots=suggested_slots, selected_date=selected_date,
                           now=date.today().isoformat(), family_members=family_members)


# ─── Available Slots API ──────────────────────────────────────────────────────
@patient_bp.route('/api/available-slots/<int:doctor_id>/<date_str>')
@login_required
def available_slots(doctor_id, date_str):
    db = get_db()
    booked = [r['time_slot'] for r in db.execute(
        "SELECT time_slot FROM appointments WHERE doctor_id = ? AND date = ? AND status = 'scheduled'",
        (doctor_id, date_str)
    ).fetchall()]
    available = [s for s in TIME_SLOTS if s not in booked]
    close_db(db)
    return jsonify({'available': available, 'booked': booked})


# ─── Appointments List ────────────────────────────────────────────────────────
@patient_bp.route('/appointments')
@login_required
def appointments():
    db = get_db()
    patient = get_patient(db)
    appts = []
    if patient:
        appts = db.execute("""
            SELECT a.*, d.name as doctor_name, d.specialization
            FROM appointments a JOIN doctors d ON a.doctor_id = d.id
            WHERE a.patient_id = ? ORDER BY a.date DESC, a.time_slot
        """, (patient['id'],)).fetchall()
    close_db(db)
    return render_template('patient/appointments.html', appointments=appts)


# ─── Cancel Appointment ──────────────────────────────────────────────────────
@patient_bp.route('/cancel/<int:appointment_id>', methods=['POST'])
@login_required
def cancel_appointment(appointment_id):
    db = get_db()
    patient = get_patient(db)
    if patient:
        db.execute("UPDATE appointments SET status = 'cancelled' WHERE id = ? AND patient_id = ?",
                    (appointment_id, patient['id']))
        db.commit()
        flash('Appointment cancelled.', 'info')
    close_db(db)
    return redirect(url_for('patient.appointments'))


# ─── Prescriptions ───────────────────────────────────────────────────────────
@patient_bp.route('/prescriptions')
@login_required
def prescriptions():
    db = get_db()
    patient = get_patient(db)
    rxs = []
    if patient:
        rxs = db.execute("""
            SELECT p.*, d.name as doctor_name, a.date as appointment_date
            FROM prescriptions p JOIN doctors d ON p.doctor_id = d.id
            LEFT JOIN appointments a ON p.appointment_id = a.id
            WHERE p.patient_id = ? ORDER BY p.created_at DESC
        """, (patient['id'],)).fetchall()
    close_db(db)
    return render_template('patient/prescriptions.html', prescriptions=rxs)


# ─── Health History ──────────────────────────────────────────────────────────
@patient_bp.route('/health-history')
@login_required
def health_history():
    db = get_db()
    patient = get_patient(db)
    records = []
    if patient:
        records = db.execute("""
            SELECT h.*, d.name as doctor_name FROM health_records h
            LEFT JOIN doctors d ON h.doctor_id = d.id
            WHERE h.patient_id = ? ORDER BY h.created_at DESC
        """, (patient['id'],)).fetchall()
    close_db(db)
    return render_template('patient/health_history.html', patient=patient, records=records)


# ─── Hospital Map ────────────────────────────────────────────────────────────
@patient_bp.route('/hospitals')
@login_required
def hospitals():
    db = get_db()
    hosp = db.execute("SELECT * FROM hospitals").fetchall()
    close_db(db)
    return render_template('patient/hospital_map.html', hospitals=hosp)


# ─── Video Consultation ──────────────────────────────────────────────────────
@patient_bp.route('/consultation/<int:appointment_id>')
@login_required
def consultation(appointment_id):
    db = get_db()
    patient = get_patient(db)
    apt = db.execute("""
        SELECT a.*, d.name as doctor_name FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        WHERE a.id = ? AND a.patient_id = ?
    """, (appointment_id, patient['id'] if patient else 0)).fetchone()
    if not apt:
        flash('Appointment not found.', 'danger')
        close_db(db)
        return redirect(url_for('patient.appointments'))
    room_id = apt['video_room_id'] or f"hms-{uuid.uuid4().hex[:10]}"
    if not apt['video_room_id']:
        db.execute("UPDATE appointments SET video_room_id = ? WHERE id = ?", (room_id, appointment_id))
        db.commit()
    close_db(db)
    return render_template('patient/consultation.html', appointment=apt, room_id=room_id, patient=patient)


# ═══════════════════════════════════════════════════════════════════════════════
# NEW: AI Symptom Triage
# ═══════════════════════════════════════════════════════════════════════════════
@patient_bp.route('/symptom-checker', methods=['GET', 'POST'])
@login_required
def symptom_checker():
    results = None
    selected_symptoms = []
    if request.method == 'POST':
        selected_symptoms = request.form.getlist('symptoms')
        if selected_symptoms:
            results = check_symptoms(selected_symptoms)
    all_symptoms = get_all_symptoms()
    return render_template('patient/symptom_checker.html', all_symptoms=all_symptoms,
                           results=results, selected_symptoms=selected_symptoms)


# ═══════════════════════════════════════════════════════════════════════════════
# NEW: Queue Status
# ═══════════════════════════════════════════════════════════════════════════════
@patient_bp.route('/queue-status')
@login_required
def queue_status():
    db = get_db()
    patient = get_patient(db)
    entries = []
    if patient:
        entries = db.execute("""
            SELECT q.*, d.name as doctor_name, a.date, a.time_slot
            FROM queue_entries q
            JOIN doctors d ON q.doctor_id = d.id
            LEFT JOIN appointments a ON q.appointment_id = a.id
            WHERE q.patient_id = ? AND q.status IN ('waiting', 'in_progress')
            ORDER BY q.created_at DESC
        """, (patient['id'],)).fetchall()
    close_db(db)
    return render_template('patient/queue_status.html', entries=entries)


# ═══════════════════════════════════════════════════════════════════════════════
# NEW: Health Reports
# ═══════════════════════════════════════════════════════════════════════════════
@patient_bp.route('/reports', methods=['GET', 'POST'])
@login_required
def reports():
    db = get_db()
    patient = get_patient(db)
    analysis = None
    if patient and request.method == 'POST':
        report_type = request.form.get('report_type', 'Blood Test')
        report_data = request.form.get('report_data', '')
        if report_data:
            analysis = analyze_report(report_data)
            db.execute("""
                INSERT INTO health_reports (patient_id, report_type, report_data, ai_summary)
                VALUES (?, ?, ?, ?)
            """, (patient['id'], report_type, report_data, analysis['summary']))
            db.commit()
            flash('Report analyzed successfully!', 'success')

    reports_list = []
    if patient:
        reports_list = db.execute(
            "SELECT * FROM health_reports WHERE patient_id = ? ORDER BY uploaded_at DESC",
            (patient['id'],)
        ).fetchall()
    close_db(db)
    return render_template('patient/reports.html', reports=reports_list, analysis=analysis)


# ═══════════════════════════════════════════════════════════════════════════════
# NEW: Follow-ups
# ═══════════════════════════════════════════════════════════════════════════════
@patient_bp.route('/follow-ups')
@login_required
def follow_ups():
    db = get_db()
    patient = get_patient(db)
    items = []
    if patient:
        items = db.execute("""
            SELECT f.*, d.name as doctor_name, d.specialization
            FROM follow_up_recommendations f
            JOIN doctors d ON f.doctor_id = d.id
            WHERE f.patient_id = ?
            ORDER BY f.status, f.recommended_date
        """, (patient['id'],)).fetchall()
    close_db(db)
    return render_template('patient/follow_ups.html', follow_ups=items)


@patient_bp.route('/follow-ups/dismiss/<int:follow_up_id>', methods=['POST'])
@login_required
def dismiss_follow_up(follow_up_id):
    db = get_db()
    db.execute("UPDATE follow_up_recommendations SET status = 'dismissed' WHERE id = ?", (follow_up_id,))
    db.commit()
    close_db(db)
    flash('Follow-up dismissed.', 'info')
    return redirect(url_for('patient.follow_ups'))


# ═══════════════════════════════════════════════════════════════════════════════
# NEW: Family Health Management
# ═══════════════════════════════════════════════════════════════════════════════
@patient_bp.route('/family', methods=['GET', 'POST'])
@login_required
def family():
    db = get_db()
    patient = get_patient(db)
    if not patient:
        flash('Patient profile not found.', 'danger')
        close_db(db)
        return redirect(url_for('patient.dashboard'))

    if request.method == 'POST':
        name = request.form['name']
        age = request.form.get('age')
        gender = request.form.get('gender')
        relationship = request.form.get('relationship', '')
        blood_group = request.form.get('blood_group', '')
        chronic = request.form.get('chronic_conditions', '')
        db.execute("""
            INSERT INTO family_members (patient_id, name, age, gender, relationship, blood_group, chronic_conditions)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (patient['id'], name, age or None, gender, relationship, blood_group, chronic))
        db.commit()
        flash(f'{name} added to your family!', 'success')

    members = db.execute("SELECT * FROM family_members WHERE patient_id = ? ORDER BY name",
                          (patient['id'],)).fetchall()
    close_db(db)
    return render_template('patient/family.html', family_members=members, patient=patient)


@patient_bp.route('/family/delete/<int:member_id>', methods=['POST'])
@login_required
def delete_family_member(member_id):
    db = get_db()
    patient = get_patient(db)
    if patient:
        db.execute("DELETE FROM family_members WHERE id = ? AND patient_id = ?", (member_id, patient['id']))
        db.commit()
        flash('Family member removed.', 'info')
    close_db(db)
    return redirect(url_for('patient.family'))


# ═══════════════════════════════════════════════════════════════════════════════
# NEW: Indoor Hospital Navigation
# ═══════════════════════════════════════════════════════════════════════════════
@patient_bp.route('/navigate/<int:hospital_id>')
@login_required
def indoor_navigation(hospital_id):
    db = get_db()
    hospital = db.execute("SELECT * FROM hospitals WHERE id = ?", (hospital_id,)).fetchone()
    doctors_list = db.execute("SELECT * FROM doctors WHERE hospital_id = ?", (hospital_id,)).fetchall()
    close_db(db)
    if not hospital:
        flash('Hospital not found.', 'danger')
        return redirect(url_for('patient.hospitals'))
    # Department/floor layout (simulated)
    departments = [
        {'name': 'Reception', 'floor': 'Ground', 'wing': 'Main', 'icon': 'info-circle'},
        {'name': 'Emergency', 'floor': 'Ground', 'wing': 'East', 'icon': 'exclamation-triangle'},
        {'name': 'Cardiology', 'floor': '1st', 'wing': 'West', 'icon': 'heart-pulse'},
        {'name': 'Orthopedics', 'floor': '1st', 'wing': 'East', 'icon': 'bandaid'},
        {'name': 'Pediatrics', 'floor': '2nd', 'wing': 'West', 'icon': 'emoji-smile'},
        {'name': 'Dermatology', 'floor': '2nd', 'wing': 'East', 'icon': 'droplet'},
        {'name': 'Pharmacy', 'floor': 'Ground', 'wing': 'West', 'icon': 'capsule'},
        {'name': 'Lab & Radiology', 'floor': 'Ground', 'wing': 'North', 'icon': 'clipboard2-pulse'},
        {'name': 'ICU', 'floor': '3rd', 'wing': 'Main', 'icon': 'hospital'},
        {'name': 'Cafeteria', 'floor': 'Ground', 'wing': 'South', 'icon': 'cup-hot'},
    ]
    return render_template('patient/indoor_nav.html', hospital=hospital,
                           departments=departments, doctors=doctors_list)
