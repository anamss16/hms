from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from database import get_db, close_db
from ai_engine import check_drug_interactions, predict_health_risks, recommend_followup
import uuid

doctor_bp = Blueprint('doctor', __name__, url_prefix='/doctor')


def get_doctor(db):
    """Get doctor record for the current user."""
    return db.execute("SELECT * FROM doctors WHERE user_id = ?", (current_user.id,)).fetchone()


# ─── Dashboard ────────────────────────────────────────────────────────────────
@doctor_bp.route('/dashboard')
@login_required
def dashboard():
    db = get_db()
    doctor = get_doctor(db)
    today_appointments = []
    total_appointments = 0
    total_prescriptions = 0
    if doctor:
        today_appointments = db.execute("""
            SELECT a.*, p.name as patient_name, p.age as patient_age,
                   p.gender as patient_gender, p.phone as patient_phone
            FROM appointments a JOIN patients p ON a.patient_id = p.id
            WHERE a.doctor_id = ? AND a.date = date('now') AND a.status = 'scheduled'
            ORDER BY a.time_slot
        """, (doctor['id'],)).fetchall()
        total_appointments = db.execute("SELECT COUNT(*) as c FROM appointments WHERE doctor_id = ?",
                                         (doctor['id'],)).fetchone()['c']
        total_prescriptions = db.execute("SELECT COUNT(*) as c FROM prescriptions WHERE doctor_id = ?",
                                          (doctor['id'],)).fetchone()['c']
    close_db(db)
    return render_template('doctor/dashboard.html', doctor=doctor,
                           today_appointments=today_appointments,
                           total_appointments=total_appointments,
                           total_prescriptions=total_prescriptions)


# ─── Appointments ─────────────────────────────────────────────────────────────
@doctor_bp.route('/appointments')
@login_required
def appointments():
    db = get_db()
    doctor = get_doctor(db)
    appts = []
    if doctor:
        appts = db.execute("""
            SELECT a.*, p.name as patient_name, p.age as patient_age,
                   p.gender as patient_gender, p.phone as patient_phone
            FROM appointments a JOIN patients p ON a.patient_id = p.id
            WHERE a.doctor_id = ? ORDER BY a.date DESC, a.time_slot
        """, (doctor['id'],)).fetchall()
    close_db(db)
    return render_template('doctor/appointments.html', appointments=appts)


# ─── Complete Appointment ─────────────────────────────────────────────────────
@doctor_bp.route('/complete/<int:appointment_id>', methods=['POST'])
@login_required
def complete_appointment(appointment_id):
    db = get_db()
    doctor = get_doctor(db)
    if doctor:
        db.execute("UPDATE appointments SET status = 'completed' WHERE id = ? AND doctor_id = ?",
                    (appointment_id, doctor['id']))

        # Auto-generate follow-up recommendation
        apt = db.execute("SELECT * FROM appointments WHERE id = ?", (appointment_id,)).fetchone()
        if apt:
            followup = recommend_followup(doctor['specialization'], apt['date'])
            db.execute("""
                INSERT INTO follow_up_recommendations (patient_id, doctor_id, appointment_id, recommended_date, reason)
                VALUES (?, ?, ?, ?, ?)
            """, (apt['patient_id'], doctor['id'], appointment_id,
                  followup.get('recommended_date'), followup['reason']))

            # Health record
            db.execute("""
                INSERT INTO health_records (patient_id, doctor_id, record_type, description)
                VALUES (?, ?, 'appointment', ?)
            """, (apt['patient_id'], doctor['id'],
                  f"Appointment completed with Dr. {doctor['name']} ({doctor['specialization']}) on {apt['date']}"))

        db.commit()
        flash('Appointment marked as completed. Follow-up recommendation created.', 'success')
    close_db(db)
    return redirect(url_for('doctor.appointments'))


# ─── Prescriptions List ──────────────────────────────────────────────────────
@doctor_bp.route('/prescriptions')
@login_required
def prescriptions():
    db = get_db()
    doctor = get_doctor(db)
    rxs = []
    if doctor:
        rxs = db.execute("""
            SELECT p.*, pt.name as patient_name, a.date as appointment_date
            FROM prescriptions p JOIN patients pt ON p.patient_id = pt.id
            LEFT JOIN appointments a ON p.appointment_id = a.id
            WHERE p.doctor_id = ? ORDER BY p.created_at DESC
        """, (doctor['id'],)).fetchall()
    close_db(db)
    return render_template('doctor/prescriptions.html', prescriptions=rxs)


# ─── Create Prescription (with Drug Safety Checker) ──────────────────────────
@doctor_bp.route('/prescribe/<int:appointment_id>', methods=['GET', 'POST'])
@login_required
def create_prescription(appointment_id):
    db = get_db()
    doctor = get_doctor(db)
    apt = db.execute("""
        SELECT a.*, p.name as patient_name FROM appointments a
        JOIN patients p ON a.patient_id = p.id WHERE a.id = ?
    """, (appointment_id,)).fetchone()

    if not apt or not doctor:
        flash('Invalid request.', 'danger')
        close_db(db)
        return redirect(url_for('doctor.appointments'))

    # Get patient's existing medications for interaction check
    existing_meds = db.execute("""
        SELECT medication FROM prescriptions
        WHERE patient_id = ? ORDER BY created_at DESC LIMIT 10
    """, (apt['patient_id'],)).fetchall()
    existing_med_names = []
    for m in existing_meds:
        existing_med_names.extend([med.strip() for med in m['medication'].split('\n') if med.strip()])

    drug_warnings = None

    if request.method == 'POST':
        medication = request.form['medication']
        dosage = request.form.get('dosage', '')
        instructions = request.form.get('instructions', '')

        # Drug interaction check
        new_meds = [med.strip() for med in medication.split('\n') if med.strip()]
        all_meds = new_meds + existing_med_names
        drug_warnings = check_drug_interactions(all_meds)

        # Check if the doctor confirmed despite warnings
        confirmed = request.form.get('confirmed', 'false')
        if drug_warnings and confirmed != 'true':
            close_db(db)
            return render_template('doctor/create_prescription.html', appointment=apt, doctor=doctor,
                                   existing_meds=existing_med_names, drug_warnings=drug_warnings,
                                   medication=medication, dosage=dosage, instructions=instructions)

        # Save prescription
        db.execute("""
            INSERT INTO prescriptions (appointment_id, doctor_id, patient_id, medication, dosage, instructions)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (appointment_id, doctor['id'], apt['patient_id'], medication, dosage, instructions))

        # Health record
        db.execute("""
            INSERT INTO health_records (patient_id, doctor_id, record_type, description)
            VALUES (?, ?, 'prescription', ?)
        """, (apt['patient_id'], doctor['id'],
              f"Prescribed: {medication} ({dosage}) — {instructions}"))

        db.commit()
        close_db(db)
        flash('Prescription created successfully!', 'success')
        return redirect(url_for('doctor.prescriptions'))

    close_db(db)
    return render_template('doctor/create_prescription.html', appointment=apt, doctor=doctor,
                           existing_meds=existing_med_names, drug_warnings=None,
                           medication='', dosage='', instructions='')


# ─── Patient History (with Health Risk Prediction) ────────────────────────────
@doctor_bp.route('/patient-history/<int:patient_id>')
@login_required
def patient_history(patient_id):
    db = get_db()
    doctor = get_doctor(db)
    patient = db.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchone()
    if not patient or not doctor:
        flash('Patient not found.', 'danger')
        close_db(db)
        return redirect(url_for('doctor.appointments'))

    records = db.execute("""
        SELECT h.*, d.name as doctor_name FROM health_records h
        LEFT JOIN doctors d ON h.doctor_id = d.id
        WHERE h.patient_id = ? ORDER BY h.created_at DESC
    """, (patient_id,)).fetchall()

    prescriptions_list = db.execute("""
        SELECT p.*, d.name as doctor_name FROM prescriptions p
        JOIN doctors d ON p.doctor_id = d.id
        WHERE p.patient_id = ? ORDER BY p.created_at DESC
    """, (patient_id,)).fetchall()

    past_appointments = db.execute("""
        SELECT a.*, d.name as doctor_name FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        WHERE a.patient_id = ? ORDER BY a.date DESC
    """, (patient_id,)).fetchall()

    # Health Risk Prediction
    try:
        chronic = patient['chronic_conditions']
    except (IndexError, KeyError):
        chronic = None
    try:
        blood = patient['blood_group']
    except (IndexError, KeyError):
        blood = None
    risk_data = predict_health_risks(
        age=patient['age'],
        gender=patient['gender'],
        chronic_conditions=chronic,
        blood_group=blood
    )

    close_db(db)
    return render_template('doctor/patient_history.html', patient=patient, records=records,
                           prescriptions=prescriptions_list, past_appointments=past_appointments,
                           risk_data=risk_data)


# ─── Video Consultation ──────────────────────────────────────────────────────
@doctor_bp.route('/consultation/<int:appointment_id>')
@login_required
def consultation(appointment_id):
    db = get_db()
    doctor = get_doctor(db)
    apt = db.execute("""
        SELECT a.*, p.name as patient_name FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        WHERE a.id = ? AND a.doctor_id = ?
    """, (appointment_id, doctor['id'] if doctor else 0)).fetchone()
    if not apt:
        flash('Appointment not found.', 'danger')
        close_db(db)
        return redirect(url_for('doctor.appointments'))
    room_id = apt['video_room_id'] or f"hms-{uuid.uuid4().hex[:10]}"
    if not apt['video_room_id']:
        db.execute("UPDATE appointments SET video_room_id = ? WHERE id = ?", (room_id, appointment_id))
        db.commit()
    close_db(db)
    return render_template('doctor/consultation.html', appointment=apt, room_id=room_id, doctor=doctor)


# ─── Smart Follow-Up (Manual Create) ─────────────────────────────────────────
@doctor_bp.route('/follow-up/create/<int:appointment_id>', methods=['POST'])
@login_required
def create_follow_up(appointment_id):
    db = get_db()
    doctor = get_doctor(db)
    apt = db.execute("SELECT * FROM appointments WHERE id = ? AND doctor_id = ?",
                      (appointment_id, doctor['id'] if doctor else 0)).fetchone()
    if apt and doctor:
        rec_date = request.form.get('recommended_date', '')
        reason = request.form.get('reason', 'Follow-up recommended by doctor.')
        db.execute("""
            INSERT INTO follow_up_recommendations (patient_id, doctor_id, appointment_id, recommended_date, reason)
            VALUES (?, ?, ?, ?, ?)
        """, (apt['patient_id'], doctor['id'], appointment_id, rec_date, reason))
        db.commit()
        flash('Follow-up recommendation created.', 'success')
    close_db(db)
    return redirect(url_for('doctor.appointments'))
