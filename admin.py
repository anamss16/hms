from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from werkzeug.security import generate_password_hash
from database import get_db, close_db
from ai_engine import detect_outbreaks

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def admin_required(f):
    """Decorator to restrict access to admin users."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Admin access required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


# ─── Dashboard ────────────────────────────────────────────────────────────────
@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    db = get_db()
    total_doctors = db.execute("SELECT COUNT(*) as c FROM doctors").fetchone()['c']
    total_patients = db.execute("SELECT COUNT(*) as c FROM patients").fetchone()['c']
    total_appointments = db.execute("SELECT COUNT(*) as c FROM appointments").fetchone()['c']
    total_hospitals = db.execute("SELECT COUNT(*) as c FROM hospitals").fetchone()['c']
    today_appointments = db.execute(
        "SELECT COUNT(*) as c FROM appointments WHERE date = date('now') AND status = 'scheduled'"
    ).fetchone()['c']

    recent_appointments = db.execute("""
        SELECT a.*, p.name as patient_name, d.name as doctor_name
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
        ORDER BY a.created_at DESC LIMIT 10
    """).fetchall()
    close_db(db)
    return render_template('admin/dashboard.html',
                           total_doctors=total_doctors, total_patients=total_patients,
                           total_appointments=total_appointments, total_hospitals=total_hospitals,
                           today_appointments=today_appointments,
                           recent_appointments=recent_appointments)


# ─── Doctors CRUD ─────────────────────────────────────────────────────────────
@admin_bp.route('/doctors')
@login_required
@admin_required
def doctors():
    db = get_db()
    docs = db.execute("""
        SELECT d.*, h.name as hospital_name FROM doctors d
        LEFT JOIN hospitals h ON d.hospital_id = h.id ORDER BY d.name
    """).fetchall()
    close_db(db)
    return render_template('admin/doctors.html', doctors=docs)


@admin_bp.route('/doctors/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_doctor():
    db = get_db()
    if request.method == 'POST':
        name = request.form['name']
        specialization = request.form['specialization']
        phone = request.form.get('phone', '')
        hospital_id = request.form.get('hospital_id') or None
        username = request.form.get('username', '')
        email = request.form.get('email', '')
        password = request.form.get('password', '')

        user_id = None
        if username and email and password:
            cursor = db.execute(
                "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, 'doctor')",
                (username, email, generate_password_hash(password))
            )
            user_id = cursor.lastrowid

        db.execute(
            "INSERT INTO doctors (user_id, hospital_id, name, specialization, phone) VALUES (?, ?, ?, ?, ?)",
            (user_id, hospital_id, name, specialization, phone)
        )
        db.commit()
        flash(f'Doctor {name} added successfully!', 'success')
        close_db(db)
        return redirect(url_for('admin.doctors'))

    hospitals = db.execute("SELECT * FROM hospitals").fetchall()
    close_db(db)
    return render_template('admin/add_doctor.html', hospitals=hospitals)


@admin_bp.route('/doctors/edit/<int:doctor_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_doctor(doctor_id):
    db = get_db()
    doctor = db.execute("SELECT * FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
    if not doctor:
        close_db(db)
        flash('Doctor not found.', 'danger')
        return redirect(url_for('admin.doctors'))

    if request.method == 'POST':
        db.execute("""
            UPDATE doctors SET name=?, specialization=?, phone=?, hospital_id=?, available=?
            WHERE id=?
        """, (request.form['name'], request.form['specialization'],
              request.form.get('phone', ''), request.form.get('hospital_id') or None,
              1 if request.form.get('available') else 0, doctor_id))
        db.commit()
        flash('Doctor updated.', 'success')
        close_db(db)
        return redirect(url_for('admin.doctors'))

    hospitals = db.execute("SELECT * FROM hospitals").fetchall()
    close_db(db)
    return render_template('admin/edit_doctor.html', doctor=doctor, hospitals=hospitals)


@admin_bp.route('/doctors/delete/<int:doctor_id>', methods=['POST'])
@login_required
@admin_required
def delete_doctor(doctor_id):
    db = get_db()
    db.execute("DELETE FROM doctors WHERE id = ?", (doctor_id,))
    db.commit()
    flash('Doctor deleted.', 'info')
    close_db(db)
    return redirect(url_for('admin.doctors'))


# ─── Patients List ────────────────────────────────────────────────────────────
@admin_bp.route('/patients')
@login_required
@admin_required
def patients():
    db = get_db()
    pts = db.execute("SELECT * FROM patients ORDER BY name").fetchall()
    close_db(db)
    return render_template('admin/patients.html', patients=pts)


# ─── Appointments / Reassign ─────────────────────────────────────────────────
@admin_bp.route('/appointments')
@login_required
@admin_required
def appointments():
    db = get_db()
    appts = db.execute("""
        SELECT a.*, p.name as patient_name, d.name as doctor_name
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
        ORDER BY a.date DESC, a.time_slot
    """).fetchall()
    close_db(db)
    return render_template('admin/appointments.html', appointments=appts)


@admin_bp.route('/appointments/reassign/<int:appointment_id>', methods=['POST'])
@login_required
@admin_required
def reassign_appointment(appointment_id):
    db = get_db()
    new_doctor_id = request.form['new_doctor_id']
    db.execute("UPDATE appointments SET doctor_id = ? WHERE id = ?", (new_doctor_id, appointment_id))
    db.commit()
    flash('Appointment reassigned.', 'success')
    close_db(db)
    return redirect(url_for('admin.appointments'))


# ─── Hospitals CRUD ──────────────────────────────────────────────────────────
@admin_bp.route('/hospitals')
@login_required
@admin_required
def hospitals():
    db = get_db()
    hosp = db.execute("SELECT * FROM hospitals ORDER BY name").fetchall()
    close_db(db)
    return render_template('admin/hospitals.html', hospitals=hosp)


@admin_bp.route('/hospitals/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_hospital():
    if request.method == 'POST':
        db = get_db()
        db.execute("""
            INSERT INTO hospitals (name, address, city, phone, ambulance_number, latitude, longitude, total_beds, available_beds)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (request.form['name'], request.form.get('address', ''),
              request.form.get('city', ''), request.form.get('phone', ''),
              request.form.get('ambulance_number', ''),
              request.form.get('latitude') or None, request.form.get('longitude') or None,
              request.form.get('total_beds', 100), request.form.get('available_beds', 80)))
        db.commit()
        flash('Hospital added!', 'success')
        close_db(db)
        return redirect(url_for('admin.hospitals'))
    return render_template('admin/add_hospital.html')


@admin_bp.route('/hospitals/edit/<int:hospital_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_hospital(hospital_id):
    db = get_db()
    hospital = db.execute("SELECT * FROM hospitals WHERE id = ?", (hospital_id,)).fetchone()
    if not hospital:
        close_db(db)
        flash('Hospital not found.', 'danger')
        return redirect(url_for('admin.hospitals'))

    if request.method == 'POST':
        db.execute("""
            UPDATE hospitals SET name=?, address=?, city=?, phone=?, ambulance_number=?, latitude=?, longitude=?,
            total_beds=?, available_beds=?
            WHERE id=?
        """, (request.form['name'], request.form.get('address', ''),
              request.form.get('city', ''), request.form.get('phone', ''),
              request.form.get('ambulance_number', ''),
              request.form.get('latitude') or None, request.form.get('longitude') or None,
              request.form.get('total_beds', hospital['total_beds']),
              request.form.get('available_beds', hospital['available_beds']),
              hospital_id))
        db.commit()
        flash('Hospital updated.', 'success')
        close_db(db)
        return redirect(url_for('admin.hospitals'))

    close_db(db)
    return render_template('admin/edit_hospital.html', hospital=hospital)


@admin_bp.route('/hospitals/delete/<int:hospital_id>', methods=['POST'])
@login_required
@admin_required
def delete_hospital(hospital_id):
    db = get_db()
    db.execute("DELETE FROM hospitals WHERE id = ?", (hospital_id,))
    db.commit()
    flash('Hospital deleted.', 'info')
    close_db(db)
    return redirect(url_for('admin.hospitals'))


# ═══════════════════════════════════════════════════════════════════════════════
# NEW: Queue Management
# ═══════════════════════════════════════════════════════════════════════════════
@admin_bp.route('/queue')
@login_required
@admin_required
def queue():
    db = get_db()
    entries = db.execute("""
        SELECT q.*, p.name as patient_name, d.name as doctor_name,
               h.name as hospital_name, a.date, a.time_slot
        FROM queue_entries q
        JOIN patients p ON q.patient_id = p.id
        JOIN doctors d ON q.doctor_id = d.id
        LEFT JOIN hospitals h ON q.hospital_id = h.id
        LEFT JOIN appointments a ON q.appointment_id = a.id
        ORDER BY q.priority_score DESC, q.created_at
    """).fetchall()
    close_db(db)
    return render_template('admin/queue.html', entries=entries)


# ═══════════════════════════════════════════════════════════════════════════════
# NEW: Disease Outbreak Detection
# ═══════════════════════════════════════════════════════════════════════════════
@admin_bp.route('/outbreaks')
@login_required
@admin_required
def outbreaks():
    db = get_db()
    # Get recent health records (last 30 days)
    records = db.execute("""
        SELECT h.*, ho.name as hospital_name
        FROM health_records h
        LEFT JOIN doctors d ON h.doctor_id = d.id
        LEFT JOIN hospitals ho ON d.hospital_id = ho.id
        WHERE h.created_at >= date('now', '-30 day')
    """).fetchall()

    alerts = detect_outbreaks([dict(r) for r in records])

    # Get existing alerts from DB
    saved_alerts = db.execute(
        "SELECT * FROM outbreak_alerts ORDER BY detected_at DESC"
    ).fetchall()

    close_db(db)
    return render_template('admin/outbreaks.html', alerts=alerts, saved_alerts=saved_alerts)


# ═══════════════════════════════════════════════════════════════════════════════
# NEW: Hospital Analytics (Digital Twin Dashboard)
# ═══════════════════════════════════════════════════════════════════════════════
@admin_bp.route('/analytics')
@login_required
@admin_required
def analytics():
    db = get_db()

    # Hospital stats
    hospitals_data = db.execute("SELECT * FROM hospitals").fetchall()

    # Appointments by status
    status_stats = db.execute("""
        SELECT status, COUNT(*) as count FROM appointments GROUP BY status
    """).fetchall()

    # Appointments by day (last 7 days)
    daily_stats = db.execute("""
        SELECT date, COUNT(*) as count FROM appointments
        WHERE date >= date('now', '-7 day')
        GROUP BY date ORDER BY date
    """).fetchall()

    # Doctor workload
    doctor_load = db.execute("""
        SELECT d.name, COUNT(a.id) as appointment_count
        FROM doctors d LEFT JOIN appointments a ON d.id = a.doctor_id AND a.status IN ('scheduled', 'completed')
        GROUP BY d.id ORDER BY appointment_count DESC
    """).fetchall()

    # Specialization distribution
    spec_dist = db.execute("""
        SELECT specialization, COUNT(*) as count FROM doctors GROUP BY specialization
    """).fetchall()

    # Priority distribution
    priority_stats = db.execute("""
        SELECT priority, COUNT(*) as count FROM appointments GROUP BY priority
    """).fetchall()

    # Patient demographics
    age_dist = db.execute("""
        SELECT
            CASE
                WHEN age < 18 THEN 'Under 18'
                WHEN age BETWEEN 18 AND 35 THEN '18-35'
                WHEN age BETWEEN 36 AND 55 THEN '36-55'
                WHEN age > 55 THEN 'Over 55'
                ELSE 'Unknown'
            END as age_group,
            COUNT(*) as count
        FROM patients GROUP BY age_group
    """).fetchall()

    total_patients = db.execute("SELECT COUNT(*) as c FROM patients").fetchone()['c']
    total_doctors = db.execute("SELECT COUNT(*) as c FROM doctors").fetchone()['c']
    total_appointments = db.execute("SELECT COUNT(*) as c FROM appointments").fetchone()['c']

    close_db(db)
    return render_template('admin/analytics.html',
                           hospitals=hospitals_data,
                           status_stats=status_stats,
                           daily_stats=daily_stats,
                           doctor_load=doctor_load,
                           spec_dist=spec_dist,
                           priority_stats=priority_stats,
                           age_dist=age_dist,
                           total_patients=total_patients,
                           total_doctors=total_doctors,
                           total_appointments=total_appointments)
