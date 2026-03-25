"""
Seed script to populate the HMS database with sample data.
Run: python seed.py
"""
from werkzeug.security import generate_password_hash
from database import init_db, get_db, close_db


def seed():
    init_db()
    db = get_db()

    existing = db.execute("SELECT COUNT(*) as c FROM users").fetchone()['c']
    if existing > 0:
        print("Database already has data. Skipping seed.")
        close_db(db)
        return

    print("Seeding HMS V3 database...\n")

    # ── 1. Hospitals ──────────────────────────────────────────────────────────
    hospitals = [
        ('City General Hospital', '100 MG Road, Koramangala', 'Bangalore', '080-23456789', '108', 12.9352, 77.6245, 150, 120),
        ('Apollo Medical Center', '21 Nehru Place', 'Delhi', '011-98765432', '102', 28.5491, 77.2510, 200, 160),
        ('LifeCare Hospital', '5 Anna Salai', 'Chennai', '044-11223344', '044-28281010', 13.0524, 80.2508, 100, 85),
    ]
    for name, address, city, phone, ambulance, lat, lng, total, avail in hospitals:
        db.execute(
            "INSERT INTO hospitals (name, address, city, phone, ambulance_number, latitude, longitude, total_beds, available_beds) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (name, address, city, phone, ambulance, lat, lng, total, avail)
        )
        print(f"  [OK] Hospital: {name} ({city})")

    # ── 2. Admin ──────────────────────────────────────────────────────────────
    db.execute(
        "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)",
        ('admin', 'admin@hospital.com', generate_password_hash('admin123'), 'admin')
    )
    print("  [OK] Admin: admin / admin123")

    # ── 3. Doctors ────────────────────────────────────────────────────────────
    doctors = [
        ('drpriya', 'priya@hospital.com', 'doctor123', 'Priya Sharma', 'Cardiologist', '9876543210', 1),
        ('drrahul', 'rahul@hospital.com', 'doctor123', 'Rahul Verma', 'Orthopedic', '9876543211', 1),
        ('dranita', 'anita@hospital.com', 'doctor123', 'Anita Desai', 'Dermatologist', '9876543212', 2),
        ('drnaveen', 'naveen@hospital.com', 'doctor123', 'Naveen Kumar', 'Pediatrician', '9876543213', 3),
    ]
    for username, email, password, name, spec, phone, hospital_id in doctors:
        cursor = db.execute(
            "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)",
            (username, email, generate_password_hash(password), 'doctor')
        )
        user_id = cursor.lastrowid
        db.execute(
            "INSERT INTO doctors (user_id, hospital_id, name, specialization, phone) VALUES (?, ?, ?, ?, ?)",
            (user_id, hospital_id, name, spec, phone)
        )
        print(f"  [OK] Doctor: {username} / {password}  --  Dr. {name} ({spec})")

    # ── 4. Patient ────────────────────────────────────────────────────────────
    cursor = db.execute(
        "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)",
        ('patient1', 'patient1@email.com', generate_password_hash('patient123'), 'patient')
    )
    patient_user_id = cursor.lastrowid
    db.execute(
        "INSERT INTO patients (user_id, name, age, gender, phone, address, blood_group, chronic_conditions) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (patient_user_id, 'Amit Patel', 32, 'Male', '9988776655', '42 MG Road, Bangalore', 'B+', 'Hypertension')
    )
    print("  [OK] Patient: patient1 / patient123  --  Amit Patel")

    # ── 5. Appointments ───────────────────────────────────────────────────────
    db.execute(
        "INSERT INTO appointments (patient_id, doctor_id, date, time_slot, status, priority, video_room_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (1, 1, '2026-03-10', '10:00 AM', 'scheduled', 'normal', 'hms-demo-room-1')
    )
    db.execute(
        "INSERT INTO appointments (patient_id, doctor_id, date, time_slot, status, priority, video_room_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (1, 2, '2026-03-08', '02:00 PM', 'completed', 'urgent', 'hms-demo-room-2')
    )
    print("  [OK] 2 sample appointments created")

    # ── 6. Prescriptions ──────────────────────────────────────────────────────
    db.execute(
        "INSERT INTO prescriptions (appointment_id, doctor_id, patient_id, medication, dosage, instructions) VALUES (?, ?, ?, ?, ?, ?)",
        (2, 2, 1, 'Ibuprofen 400mg\nCalcium 500mg', '1 tablet twice daily after meals', 'Take for 7 days. Avoid heavy lifting.')
    )
    db.execute(
        "INSERT INTO prescriptions (appointment_id, doctor_id, patient_id, medication, dosage, instructions) VALUES (?, ?, ?, ?, ?, ?)",
        (None, 1, 1, 'Amlodipine 5mg', '1 tablet daily morning', 'Regular BP monitoring recommended.')
    )
    print("  [OK] 2 sample prescriptions created")

    # ── 7. Health Records ─────────────────────────────────────────────────────
    health_records = [
        (1, 1, 'appointment', 'Appointment with Dr. Priya Sharma (Cardiologist) on 2026-03-10 at 10:00 AM'),
        (1, 2, 'appointment', 'Appointment completed with Dr. Rahul Verma (Orthopedic) on 2026-03-08 at 02:00 PM'),
        (1, 2, 'diagnosis', 'Mild joint inflammation in right knee. Dengue suspected from blood work.'),
        (1, 2, 'prescription', 'Prescribed: Ibuprofen 400mg, Calcium 500mg (1 tablet twice daily after meals)'),
        (1, 1, 'prescription', 'Prescribed: Amlodipine 5mg (1 tablet daily morning)'),
        (1, 1, 'note', 'Patient reports occasional chest discomfort. ECG recommended.'),
        (1, None, 'symptom_check', 'AI Symptom Check: fever, headache. Possible conditions: Dengue, Flu.'),
    ]
    for patient_id, doctor_id, record_type, description in health_records:
        db.execute(
            "INSERT INTO health_records (patient_id, doctor_id, record_type, description) VALUES (?, ?, ?, ?)",
            (patient_id, doctor_id, record_type, description)
        )
    print("  [OK] 7 sample health records created")

    # ── 8. Family Members ─────────────────────────────────────────────────────
    db.execute(
        "INSERT INTO family_members (patient_id, name, age, gender, relationship, blood_group) VALUES (?, ?, ?, ?, ?, ?)",
        (1, 'Sneha Patel', 29, 'Female', 'Spouse', 'A+')
    )
    db.execute(
        "INSERT INTO family_members (patient_id, name, age, gender, relationship) VALUES (?, ?, ?, ?, ?)",
        (1, 'Arjun Patel', 5, 'Male', 'Child')
    )
    print("  [OK] 2 family members created")

    # ── 9. Follow-up Recommendations ─────────────────────────────────────────
    db.execute(
        "INSERT INTO follow_up_recommendations (patient_id, doctor_id, appointment_id, recommended_date, reason) VALUES (?, ?, ?, ?, ?)",
        (1, 2, 2, '2026-03-22', 'Follow-up to check recovery progress.')
    )
    print("  [OK] 1 follow-up recommendation created")

    # ── 10. Queue Entries ─────────────────────────────────────────────────────
    db.execute(
        "INSERT INTO queue_entries (hospital_id, doctor_id, patient_id, appointment_id, position, priority_score, estimated_wait) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (1, 1, 1, 1, 1, 10, 15)
    )
    print("  [OK] 1 queue entry created")

    # ── 11. Health Reports ────────────────────────────────────────────────────
    db.execute(
        "INSERT INTO health_reports (patient_id, report_type, report_data, ai_summary) VALUES (?, ?, ?, ?)",
        (1, 'Blood Test', 'Hemoglobin: 13.5 g/dL\nWBC: 7500 cells/mcL\nGlucose: 110 mg/dL\nCholesterol: 220 mg/dL',
         'Found 4 medical term(s) in the report. Multiple markers detected — consult your doctor for a comprehensive review.')
    )
    print("  [OK] 1 health report created")

    # ── 12. Outbreak Alerts ───────────────────────────────────────────────────
    db.execute(
        "INSERT INTO outbreak_alerts (hospital_id, disease_name, case_count, severity) VALUES (?, ?, ?, ?)",
        (1, 'Dengue', 3, 'low')
    )
    print("  [OK] 1 outbreak alert created")

    # ── 13. SMS Logs ──────────────────────────────────────────────────────────
    db.execute(
        "INSERT INTO sms_logs (phone, message, status) VALUES (?, ?, ?)",
        ('9988776655', 'HMS Reminder: Appointment with Dr. Priya Sharma on 2026-03-10 at 10:00 AM.', 'logged')
    )
    print("  [OK] 1 SMS log created")

    db.commit()
    close_db(db)
    print("\nSeed complete! Run: python app.py")
    print("\nLogin credentials:")
    print("  Admin:   admin / admin123")
    print("  Doctor:  drpriya / doctor123")
    print("  Patient: patient1 / patient123")


if __name__ == '__main__':
    seed()
