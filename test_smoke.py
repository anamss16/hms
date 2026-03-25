"""Smoke test for HMS V3 — Intelligent Healthcare Platform."""
from app import app

app.config['WTF_CSRF_ENABLED'] = False
client = app.test_client()
results = []


def check(name, condition):
    status = "PASS" if condition else "FAIL"
    results.append((name, status))
    print(f"  [{status}] {name}")


print("Running HMS V3 Smoke Tests...\n")

# ─── Auth ─────────────────────────────────────────────────────────────────────
r = client.get('/login')
check("GET /login", r.status_code == 200)
r = client.get('/register')
check("GET /register", r.status_code == 200)

# ─── Language ─────────────────────────────────────────────────────────────────
r = client.get('/set-language/hi', follow_redirects=True)
check("Language -> Hindi", r.status_code == 200)
r = client.get('/set-language/en', follow_redirects=True)
check("Language -> English", r.status_code == 200)

# ═══ ADMIN ════════════════════════════════════════════════════════════════════
r = client.post('/login', data={'username': 'admin', 'password': 'admin123'}, follow_redirects=True)
check("Admin login", r.status_code == 200 and b"Admin Dashboard" in r.data)

r = client.get('/admin/dashboard')
check("Admin dashboard", r.status_code == 200)
r = client.get('/admin/doctors')
check("Admin doctors", r.status_code == 200 and b"Priya Sharma" in r.data)
r = client.get('/admin/patients')
check("Admin patients", r.status_code == 200)
r = client.get('/admin/appointments')
check("Admin appointments", r.status_code == 200)
r = client.get('/admin/hospitals')
check("Admin hospitals", r.status_code == 200 and b"City General Hospital" in r.data)

# New admin features
r = client.get('/admin/analytics')
check("Admin analytics (Digital Twin)", r.status_code == 200 and b"Hospital Analytics" in r.data)
r = client.get('/admin/queue')
check("Admin queue management", r.status_code == 200 and b"Queue Management" in r.data)
r = client.get('/admin/outbreaks')
check("Admin outbreaks", r.status_code == 200 and b"Outbreak Detection" in r.data)

client.get('/logout')

# ═══ PATIENT ══════════════════════════════════════════════════════════════════
r = client.post('/login', data={'username': 'patient1', 'password': 'patient123'}, follow_redirects=True)
check("Patient login", r.status_code == 200 and b"Patient Dashboard" in r.data or b"Dashboard" in r.data)

r = client.get('/patient/doctors')
check("Patient doctors", r.status_code == 200)
r = client.get('/patient/book/1')
check("Patient booking page", r.status_code == 200)

# Book appointment
r = client.post('/patient/book/1', data={
    'date': '2026-03-12', 'time_slot': '11:00 AM', 'notes': 'Checkup', 'priority': 'normal'
}, follow_redirects=True)
check("Appointment booking", r.status_code == 200)

# Duplicate slot
r = client.post('/patient/book/1', data={
    'date': '2026-03-12', 'time_slot': '11:00 AM', 'notes': 'Dup', 'priority': 'normal'
}, follow_redirects=True)
check("Duplicate slot -> suggestions", r.status_code == 200 and b"already booked" in r.data)

r = client.get('/patient/appointments')
check("Patient appointments", r.status_code == 200)
r = client.get('/patient/api/available-slots/1/2026-03-12')
check("Available slots API", r.status_code == 200 and b"available" in r.data)
r = client.get('/patient/prescriptions')
check("Patient prescriptions", r.status_code == 200)
r = client.get('/patient/health-history')
check("Patient health history", r.status_code == 200)
r = client.get('/patient/hospitals')
check("Patient hospital map", r.status_code == 200)

# New patient features
r = client.get('/patient/symptom-checker')
check("Symptom checker page", r.status_code == 200 and b"Symptom" in r.data)

r = client.post('/patient/symptom-checker', data={'symptoms': ['fever', 'headache']}, follow_redirects=True)
check("Symptom checker analysis", r.status_code == 200 and b"Possible Conditions" in r.data)

r = client.get('/patient/reports')
check("Health reports page", r.status_code == 200)
r = client.post('/patient/reports', data={'report_type': 'Blood Test', 'report_data': 'hemoglobin: 13.5, glucose: 110'}, follow_redirects=True)
check("Report AI analysis", r.status_code == 200 and b"analyzed" in r.data)

r = client.get('/patient/queue-status')
check("Queue status", r.status_code == 200)
r = client.get('/patient/follow-ups')
check("Follow-ups page", r.status_code == 200)
r = client.get('/patient/family')
check("Family management", r.status_code == 200 and b"Sneha Patel" in r.data)

# Add family member
r = client.post('/patient/family', data={
    'name': 'Ravi Patel', 'age': '60', 'gender': 'Male', 'relationship': 'Parent'
}, follow_redirects=True)
check("Add family member", r.status_code == 200 and b"Ravi Patel" in r.data)

r = client.get('/patient/navigate/1')
check("Indoor navigation", r.status_code == 200 and b"Indoor Navigation" in r.data)

client.get('/logout')

# ═══ DOCTOR ═══════════════════════════════════════════════════════════════════
r = client.post('/login', data={'username': 'drpriya', 'password': 'doctor123'}, follow_redirects=True)
check("Doctor login", r.status_code == 200 and b"Doctor Dashboard" in r.data or b"Dashboard" in r.data)

r = client.get('/doctor/appointments')
check("Doctor appointments", r.status_code == 200)
r = client.get('/doctor/prescriptions')
check("Doctor prescriptions", r.status_code == 200)
r = client.get('/doctor/patient-history/1')
check("Doctor patient history + risk", r.status_code == 200 and b"Amit Patel" in r.data)
r = client.get('/doctor/consultation/1')
check("Doctor consultation", r.status_code == 200 and b"jit.si" in r.data)

# ─── Summary ──────────────────────────────────────────────────────────────────
passed = sum(1 for _, s in results if s == "PASS")
total = len(results)
print(f"\n{'='*50}")
print(f"Results: {passed}/{total} tests passed")
if passed == total:
    print("ALL TESTS PASSED!")
else:
    for name, s in results:
        if s == "FAIL":
            print(f"  FAIL: {name}")
