"""
AI Engine — Rule-based heuristic AI for HMS.
All functions use dictionaries and algorithms instead of ML models.
"""
from datetime import datetime, timedelta


# ═══════════════════════════════════════════════════════════════════════════════
# 1. AI Symptom Triage
# ═══════════════════════════════════════════════════════════════════════════════

SYMPTOM_DATABASE = {
    'fever': {
        'conditions': ['Common Cold', 'Flu', 'Dengue', 'Malaria', 'COVID-19', 'Typhoid'],
        'urgency': 'medium',
        'specialization': 'General Medicine'
    },
    'headache': {
        'conditions': ['Migraine', 'Tension Headache', 'Sinusitis', 'Hypertension'],
        'urgency': 'low',
        'specialization': 'General Medicine'
    },
    'chest pain': {
        'conditions': ['Angina', 'Heart Attack', 'GERD', 'Costochondritis'],
        'urgency': 'high',
        'specialization': 'Cardiologist'
    },
    'cough': {
        'conditions': ['Common Cold', 'Bronchitis', 'Asthma', 'Pneumonia', 'TB'],
        'urgency': 'low',
        'specialization': 'Pulmonologist'
    },
    'breathing difficulty': {
        'conditions': ['Asthma', 'Pneumonia', 'Heart Failure', 'Anxiety Attack'],
        'urgency': 'high',
        'specialization': 'Pulmonologist'
    },
    'joint pain': {
        'conditions': ['Arthritis', 'Gout', 'Ligament Injury', 'Osteoporosis'],
        'urgency': 'low',
        'specialization': 'Orthopedic'
    },
    'skin rash': {
        'conditions': ['Eczema', 'Psoriasis', 'Allergic Reaction', 'Fungal Infection'],
        'urgency': 'low',
        'specialization': 'Dermatologist'
    },
    'stomach pain': {
        'conditions': ['Gastritis', 'Ulcer', 'Appendicitis', 'Food Poisoning'],
        'urgency': 'medium',
        'specialization': 'Gastroenterologist'
    },
    'nausea': {
        'conditions': ['Gastritis', 'Food Poisoning', 'Pregnancy', 'Migraine'],
        'urgency': 'low',
        'specialization': 'General Medicine'
    },
    'fatigue': {
        'conditions': ['Anemia', 'Thyroid Disorder', 'Diabetes', 'Depression'],
        'urgency': 'low',
        'specialization': 'General Medicine'
    },
    'dizziness': {
        'conditions': ['Low BP', 'Vertigo', 'Anemia', 'Inner Ear Infection'],
        'urgency': 'medium',
        'specialization': 'ENT Specialist'
    },
    'back pain': {
        'conditions': ['Muscle Strain', 'Slipped Disc', 'Kidney Stones', 'Sciatica'],
        'urgency': 'low',
        'specialization': 'Orthopedic'
    },
    'sore throat': {
        'conditions': ['Tonsillitis', 'Pharyngitis', 'Strep Throat', 'Common Cold'],
        'urgency': 'low',
        'specialization': 'ENT Specialist'
    },
    'eye pain': {
        'conditions': ['Conjunctivitis', 'Glaucoma', 'Eye Strain', 'Corneal Ulcer'],
        'urgency': 'medium',
        'specialization': 'Ophthalmologist'
    },
    'high blood pressure': {
        'conditions': ['Hypertension', 'Kidney Disease', 'Stress'],
        'urgency': 'medium',
        'specialization': 'Cardiologist'
    },
    'weight loss': {
        'conditions': ['Diabetes', 'Hyperthyroidism', 'Cancer', 'TB'],
        'urgency': 'medium',
        'specialization': 'General Medicine'
    },
    'palpitations': {
        'conditions': ['Arrhythmia', 'Anxiety', 'Anemia', 'Thyroid Disorder'],
        'urgency': 'high',
        'specialization': 'Cardiologist'
    },
    'numbness': {
        'conditions': ['Neuropathy', 'Stroke', 'Carpal Tunnel', 'Multiple Sclerosis'],
        'urgency': 'high',
        'specialization': 'Neurologist'
    },
    'frequent urination': {
        'conditions': ['Diabetes', 'UTI', 'Prostate Issue', 'Kidney Disease'],
        'urgency': 'medium',
        'specialization': 'Urologist'
    },
    'abdominal swelling': {
        'conditions': ['Liver Disease', 'Ascites', 'Ovarian Cyst', 'Hernia'],
        'urgency': 'medium',
        'specialization': 'Gastroenterologist'
    },
}

URGENCY_LEVELS = {
    'low': {'label': 'Low', 'color': 'success', 'advice': 'You can schedule a regular appointment.'},
    'medium': {'label': 'Moderate', 'color': 'warning', 'advice': 'Consider seeing a doctor within 1-2 days.'},
    'high': {'label': 'High', 'color': 'danger', 'advice': 'Please seek medical attention immediately or visit the emergency room.'},
}


def check_symptoms(symptoms_list):
    """Analyze symptoms and return possible conditions, urgency, and recommended specialization."""
    if not symptoms_list:
        return {'conditions': [], 'urgency': 'low', 'specializations': [], 'advice': ''}

    condition_scores = {}
    max_urgency = 'low'
    urgency_rank = {'low': 0, 'medium': 1, 'high': 2}
    specializations = set()

    for symptom in symptoms_list:
        symptom_lower = symptom.lower().strip()
        if symptom_lower in SYMPTOM_DATABASE:
            data = SYMPTOM_DATABASE[symptom_lower]
            for cond in data['conditions']:
                condition_scores[cond] = condition_scores.get(cond, 0) + 1
            if urgency_rank.get(data['urgency'], 0) > urgency_rank.get(max_urgency, 0):
                max_urgency = data['urgency']
            specializations.add(data['specialization'])

    # Sort conditions by match count
    sorted_conditions = sorted(condition_scores.items(), key=lambda x: -x[1])
    top_conditions = [{'name': c, 'match_score': s, 'confidence': min(95, s * 30 + 20)}
                      for c, s in sorted_conditions[:5]]

    urgency_info = URGENCY_LEVELS.get(max_urgency, URGENCY_LEVELS['low'])

    return {
        'conditions': top_conditions,
        'urgency': max_urgency,
        'urgency_info': urgency_info,
        'specializations': list(specializations),
        'symptoms_analyzed': len(symptoms_list),
    }


# ═══════════════════════════════════════════════════════════════════════════════
# 2. Waiting Time Predictor
# ═══════════════════════════════════════════════════════════════════════════════

def predict_wait_time(queue_position, avg_consultation_time=15, priority='normal'):
    """Predict estimated waiting time in minutes."""
    base_wait = queue_position * avg_consultation_time
    if priority == 'emergency':
        base_wait = max(5, base_wait * 0.2)
    elif priority == 'urgent':
        base_wait = max(10, base_wait * 0.5)
    return int(base_wait)


def calculate_priority_score(priority, age=None, chronic_conditions=None):
    """Calculate a priority score for queue ordering."""
    base = {'emergency': 100, 'urgent': 60, 'normal': 10}.get(priority, 10)
    if age and age > 65:
        base += 15
    if age and age < 5:
        base += 10
    if chronic_conditions:
        base += len(chronic_conditions.split(',')) * 5
    return base


# ═══════════════════════════════════════════════════════════════════════════════
# 3. Drug Interaction Checker
# ═══════════════════════════════════════════════════════════════════════════════

DRUG_INTERACTIONS = {
    ('aspirin', 'warfarin'): 'HIGH RISK: Increased bleeding risk. Avoid combination.',
    ('aspirin', 'ibuprofen'): 'MODERATE: May reduce aspirin\'s cardioprotective effect.',
    ('metformin', 'alcohol'): 'HIGH RISK: Risk of lactic acidosis.',
    ('lisinopril', 'potassium'): 'MODERATE: Risk of hyperkalemia.',
    ('amlodipine', 'simvastatin'): 'MODERATE: Increased risk of muscle damage.',
    ('ciprofloxacin', 'antacids'): 'MODERATE: Reduced antibiotic absorption.',
    ('methotrexate', 'ibuprofen'): 'HIGH RISK: Increased methotrexate toxicity.',
    ('ssri', 'tramadol'): 'HIGH RISK: Serotonin syndrome risk.',
    ('warfarin', 'paracetamol'): 'LOW: Monitor INR with prolonged paracetamol use.',
    ('digoxin', 'amiodarone'): 'HIGH RISK: Digoxin toxicity risk.',
    ('insulin', 'metformin'): 'LOW: Generally safe, monitor blood sugar closely.',
    ('omeprazole', 'clopidogrel'): 'MODERATE: May reduce clopidogrel effectiveness.',
    ('atorvastatin', 'erythromycin'): 'MODERATE: Increased statin levels.',
    ('diclofenac', 'aspirin'): 'MODERATE: Increased GI bleeding risk.',
    ('prednisone', 'ibuprofen'): 'MODERATE: Increased GI bleeding risk.',
}


def check_drug_interactions(medications_list):
    """Check for known drug interactions between a list of medications."""
    if not medications_list or len(medications_list) < 2:
        return []

    warnings = []
    meds_lower = [m.lower().strip() for m in medications_list]

    for i in range(len(meds_lower)):
        for j in range(i + 1, len(meds_lower)):
            pair = tuple(sorted([meds_lower[i], meds_lower[j]]))
            if pair in DRUG_INTERACTIONS:
                warnings.append({
                    'drug1': medications_list[i],
                    'drug2': medications_list[j],
                    'warning': DRUG_INTERACTIONS[pair],
                    'severity': 'high' if 'HIGH RISK' in DRUG_INTERACTIONS[pair] else 'moderate' if 'MODERATE' in DRUG_INTERACTIONS[pair] else 'low'
                })
            # Also check partial matches
            for known_pair, warning_text in DRUG_INTERACTIONS.items():
                if (known_pair[0] in meds_lower[i] and known_pair[1] in meds_lower[j]) or \
                   (known_pair[1] in meds_lower[i] and known_pair[0] in meds_lower[j]):
                    if not any(w['drug1'] == medications_list[i] and w['drug2'] == medications_list[j] for w in warnings):
                        warnings.append({
                            'drug1': medications_list[i],
                            'drug2': medications_list[j],
                            'warning': warning_text,
                            'severity': 'high' if 'HIGH RISK' in warning_text else 'moderate' if 'MODERATE' in warning_text else 'low'
                        })
    return warnings


# ═══════════════════════════════════════════════════════════════════════════════
# 4. Health Risk Prediction
# ═══════════════════════════════════════════════════════════════════════════════

CHRONIC_RISK_MAP = {
    'diabetes': {'risks': ['Heart Disease', 'Kidney Disease', 'Neuropathy', 'Retinopathy'], 'base_score': 40},
    'hypertension': {'risks': ['Stroke', 'Heart Attack', 'Kidney Failure'], 'base_score': 35},
    'obesity': {'risks': ['Diabetes', 'Heart Disease', 'Joint Problems'], 'base_score': 30},
    'asthma': {'risks': ['Respiratory Failure', 'Pneumonia'], 'base_score': 25},
    'smoking': {'risks': ['Lung Cancer', 'COPD', 'Heart Disease'], 'base_score': 45},
    'heart disease': {'risks': ['Heart Attack', 'Stroke', 'Heart Failure'], 'base_score': 50},
    'thyroid': {'risks': ['Weight Issues', 'Heart Problems', 'Osteoporosis'], 'base_score': 20},
    'anemia': {'risks': ['Fatigue', 'Heart Problems', 'Immune Weakness'], 'base_score': 15},
}


def predict_health_risks(age=None, gender=None, chronic_conditions=None, blood_group=None):
    """Predict health risks based on patient data."""
    risks = []
    overall_score = 0

    # Age factor
    if age:
        if age > 60:
            overall_score += 20
            risks.append({'risk': 'Age-related conditions', 'score': 20, 'category': 'age'})
        elif age > 45:
            overall_score += 10
            risks.append({'risk': 'Middle-age screening recommended', 'score': 10, 'category': 'age'})

    # Chronic conditions
    if chronic_conditions:
        conditions = [c.strip().lower() for c in chronic_conditions.split(',')]
        for condition in conditions:
            for key, data in CHRONIC_RISK_MAP.items():
                if key in condition:
                    for risk in data['risks']:
                        risks.append({
                            'risk': risk,
                            'score': data['base_score'],
                            'category': 'chronic',
                            'source': condition.title()
                        })
                    overall_score += data['base_score']

    # Cap at 100
    overall_score = min(100, overall_score)

    # Risk level
    if overall_score >= 60:
        level = 'high'
    elif overall_score >= 30:
        level = 'moderate'
    else:
        level = 'low'

    return {
        'overall_score': overall_score,
        'level': level,
        'risks': risks[:8],  # Top 8 risks
        'recommendations': _get_risk_recommendations(level, age, chronic_conditions)
    }


def _get_risk_recommendations(level, age, chronic_conditions):
    recs = []
    if level in ('high', 'moderate'):
        recs.append('Schedule regular health checkups every 3-6 months.')
        recs.append('Maintain a balanced diet and exercise routine.')
    if age and age > 45:
        recs.append('Get annual cardiac screening.')
        recs.append('Regular blood sugar and cholesterol tests.')
    if chronic_conditions and 'diabetes' in chronic_conditions.lower():
        recs.append('Monitor blood sugar daily.')
        recs.append('Annual eye and kidney function tests.')
    if chronic_conditions and 'hypertension' in chronic_conditions.lower():
        recs.append('Monitor blood pressure regularly.')
        recs.append('Reduce sodium intake.')
    if not recs:
        recs.append('Continue maintaining a healthy lifestyle.')
    return recs


# ═══════════════════════════════════════════════════════════════════════════════
# 5. AI Report Analyzer
# ═══════════════════════════════════════════════════════════════════════════════

MEDICAL_TERMS = {
    'hemoglobin': 'Hemoglobin (Hb) is the protein in red blood cells that carries oxygen. Normal: 12-17 g/dL.',
    'wbc': 'White Blood Cell count measures immune cells. Normal: 4,500-11,000 cells/mcL. High = possible infection.',
    'rbc': 'Red Blood Cell count. Normal: 4.5-5.5 million cells/mcL. Low = anemia.',
    'platelet': 'Platelets help blood clotting. Normal: 150,000-400,000/mcL. Low = bleeding risk.',
    'creatinine': 'Creatinine measures kidney function. Normal: 0.6-1.2 mg/dL. High = kidney stress.',
    'glucose': 'Blood glucose measures sugar levels. Fasting normal: 70-100 mg/dL. High = diabetes risk.',
    'cholesterol': 'Total cholesterol. Desirable: below 200 mg/dL. High levels increase heart disease risk.',
    'bilirubin': 'Bilirubin is produced by liver. Normal: 0.1-1.2 mg/dL. High = liver or bile duct issue.',
    'albumin': 'Albumin is a liver protein. Normal: 3.5-5.5 g/dL. Low = liver disease or malnutrition.',
    'tsh': 'Thyroid Stimulating Hormone. Normal: 0.4-4.0 mIU/L. Abnormal = thyroid disorder.',
    'hba1c': 'HbA1c measures average blood sugar over 3 months. Normal: below 5.7%. Diabetic: above 6.5%.',
    'sgpt': 'SGPT/ALT is a liver enzyme. Normal: 7-56 U/L. High = liver damage.',
    'sgot': 'SGOT/AST is a liver enzyme. Normal: 10-40 U/L. High = liver or heart damage.',
    'uric acid': 'Uric acid. Normal: 3.5-7.2 mg/dL. High = gout risk.',
    'esr': 'Erythrocyte Sedimentation Rate measures inflammation. Normal: 0-20 mm/hr.',
    'bp': 'Blood Pressure. Normal: 120/80 mmHg. High (>140/90) = hypertension risk.',
}


def analyze_report(report_text):
    """Analyze a medical report and provide simplified explanations."""
    if not report_text:
        return {'findings': [], 'summary': 'No report data to analyze.'}

    findings = []
    report_lower = report_text.lower()

    for term, explanation in MEDICAL_TERMS.items():
        if term in report_lower:
            findings.append({'term': term.upper(), 'explanation': explanation})

    summary = f"Found {len(findings)} medical term(s) in the report. " if findings else "No recognized medical terms found. "
    if len(findings) > 3:
        summary += "Multiple markers detected — consult your doctor for a comprehensive review."
    elif findings:
        summary += "Review the explanations below for a simplified understanding."

    return {'findings': findings, 'summary': summary}


# ═══════════════════════════════════════════════════════════════════════════════
# 6. Smart Follow-Up
# ═══════════════════════════════════════════════════════════════════════════════

FOLLOW_UP_RULES = {
    'cardiologist': {'days': 30, 'reason': 'Cardiac follow-up for continued monitoring.'},
    'orthopedic': {'days': 14, 'reason': 'Follow-up to check recovery progress.'},
    'dermatologist': {'days': 21, 'reason': 'Skin condition follow-up.'},
    'general medicine': {'days': 7, 'reason': 'General health follow-up.'},
    'pediatrician': {'days': 14, 'reason': 'Child health follow-up.'},
    'neurologist': {'days': 30, 'reason': 'Neurological condition monitoring.'},
    'pulmonologist': {'days': 21, 'reason': 'Respiratory follow-up.'},
    'ent specialist': {'days': 14, 'reason': 'ENT follow-up check.'},
    'ophthalmologist': {'days': 30, 'reason': 'Eye health follow-up.'},
    'gastroenterologist': {'days': 14, 'reason': 'Digestive health follow-up.'},
    'urologist': {'days': 21, 'reason': 'Urological follow-up.'},
}


def recommend_followup(specialization, appointment_date=None):
    """Recommend follow-up based on doctor specialization."""
    spec_lower = specialization.lower() if specialization else ''
    rule = FOLLOW_UP_RULES.get(spec_lower, {'days': 14, 'reason': 'General follow-up recommended.'})

    if appointment_date:
        try:
            apt_date = datetime.strptime(appointment_date, '%Y-%m-%d')
            follow_date = apt_date + timedelta(days=rule['days'])
            rule['recommended_date'] = follow_date.strftime('%Y-%m-%d')
        except ValueError:
            rule['recommended_date'] = None
    else:
        rule['recommended_date'] = (datetime.now() + timedelta(days=rule['days'])).strftime('%Y-%m-%d')

    return rule


# ═══════════════════════════════════════════════════════════════════════════════
# 7. Disease Outbreak Detection
# ═══════════════════════════════════════════════════════════════════════════════

OUTBREAK_THRESHOLDS = {
    'dengue': 5,
    'malaria': 5,
    'covid': 3,
    'flu': 10,
    'typhoid': 4,
    'cholera': 3,
    'tb': 3,
    'pneumonia': 5,
}


def detect_outbreaks(health_records):
    """Detect potential disease outbreaks from recent health records."""
    disease_counts = {}

    for record in health_records:
        desc = record['description'].lower() if record.get('description') else ''
        for disease in OUTBREAK_THRESHOLDS:
            if disease in desc:
                disease_counts[disease] = disease_counts.get(disease, 0) + 1

    alerts = []
    for disease, count in disease_counts.items():
        threshold = OUTBREAK_THRESHOLDS.get(disease, 5)
        if count >= threshold:
            severity = 'critical' if count >= threshold * 2 else 'high' if count >= threshold * 1.5 else 'medium'
            alerts.append({
                'disease': disease.title(),
                'cases': count,
                'threshold': threshold,
                'severity': severity,
            })

    return sorted(alerts, key=lambda x: x['cases'], reverse=True)


# ═══════════════════════════════════════════════════════════════════════════════
# 8. Available symptoms list (for UI autocomplete)
# ═══════════════════════════════════════════════════════════════════════════════

def get_all_symptoms():
    """Return list of all known symptoms for UI autocomplete."""
    return sorted(SYMPTOM_DATABASE.keys())
