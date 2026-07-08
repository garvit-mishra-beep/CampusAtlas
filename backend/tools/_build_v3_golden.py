"""
Build REAL_GOLDEN_SET_V3.json — 105 questions across 9 categories.
Uses extended corpus (44 documents, 45 chunks, IDs 0-44).
"""
import json

with open("evaluation/corpus/chunk_mapping_extended.json") as f:
    mapping = json.load(f)

# Build lookup: document_name -> list of chunk_ids
docs_to_chunks = {}
for c in mapping:
    docs_to_chunks.setdefault(c["document_name"], []).append(c["chunk_id"])

def all_chunk_ids(doc_names):
    ids = []
    for d in doc_names:
        ids.extend(docs_to_chunks.get(d, []))
    return sorted(set(ids), key=int)

def entry(question, docs, primary_id, secondary_ids, category, dept, tier=1, week="", notes=""):
    relevant = sorted([primary_id] + secondary_ids, key=int)
    doc_chunks = all_chunk_ids(docs)
    e = {
        "question": question,
        "relevant_documents": docs,
        "relevant_chunks": relevant,
        "expected_documents": docs,
        "expected_chunk_ids": relevant,
        "all_document_chunks": doc_chunks,
        "primary_chunk": primary_id,
        "secondary_chunks": sorted(secondary_ids, key=int),
        "category": category,
        "tier_level": tier,
        "department": dept,
    }
    if notes:
        e["notes"] = notes
    return e

golden_v3 = []

# ============================================================================
# 1. ADMISSIONS (13 questions)
# ============================================================================

# Q0 (V2) — CS admission requirements
golden_v3.append(entry(
    "What are the admission requirements for the Computer Science undergraduate program?",
    ["undergraduate_catalog_2023-2024.pdf", "cs_department_handbook.pdf", "academic_catalog.pdf"],
    "22", ["7", "24"],
    "Admissions", "Computer Science", 1
))

golden_v3.append(entry(
    "What is the minimum GPA required for freshman admission to the university?",
    ["undergraduate_catalog_2023-2024.pdf"],
    "22", [],
    "Admissions", "Admissions", 1
))

golden_v3.append(entry(
    "What standardized tests are required for undergraduate admission?",
    ["undergraduate_catalog_2023-2024.pdf"],
    "22", [],
    "Admissions", "Admissions", 1
))

golden_v3.append(entry(
    "What is the application deadline for fall semester admission?",
    ["undergraduate_catalog_2023-2024.pdf"],
    "22", [],
    "Admissions", "Admissions", 1
))

golden_v3.append(entry(
    "What are the admission requirements for transfer students?",
    ["undergraduate_catalog_2023-2024.pdf"],
    "22", ["19"],
    "Admissions", "Admissions", 1
))

golden_v3.append(entry(
    "What are the English proficiency requirements for international applicants?",
    ["undergraduate_catalog_2023-2024.pdf", "international_student_services.pdf"],
    "22", ["40"],
    "Admissions", "International", 1
))

golden_v3.append(entry(
    "What is the TOEFL score requirement for international undergraduate applicants?",
    ["undergraduate_catalog_2023-2024.pdf"],
    "22", [],
    "Admissions", "International", 1
))

golden_v3.append(entry(
    "What are the requirements for graduate school admission?",
    ["graduate_admissions_guide.pdf"],
    "41", [],
    "Admissions", "Graduate", 1
))

golden_v3.append(entry(
    "What graduate programs does the university offer?",
    ["graduate_admissions_guide.pdf"],
    "41", [],
    "Admissions", "Graduate", 1
))

golden_v3.append(entry(
    "What is the graduate application fee and are there waivers?",
    ["graduate_admissions_guide.pdf"],
    "41", [],
    "Admissions", "Graduate", 1
))

golden_v3.append(entry(
    "What is the deadline for graduate school applications?",
    ["graduate_admissions_guide.pdf"],
    "41", [],
    "Admissions", "Graduate", 1
))

golden_v3.append(entry(
    "Are graduate assistantships available and how do I apply?",
    ["graduate_admissions_guide.pdf"],
    "41", [],
    "Admissions", "Graduate", 1
))

golden_v3.append(entry(
    "What is the GRE requirement for graduate programs?",
    ["graduate_admissions_guide.pdf"],
    "41", [],
    "Admissions", "Graduate", 1
))

# ============================================================================
# 2. ATTENDANCE (8 questions)
# ============================================================================

# Q1 (V2)
golden_v3.append(entry(
    "What is the minimum attendance requirement for undergraduate courses?",
    ["attendance_policy.pdf", "academic_regulations.pdf"],
    "4", ["1"],
    "Attendance", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What percentage of classes must I attend to receive credit?",
    ["attendance_policy.pdf"],
    "4", [],
    "Attendance", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What constitutes an excused absence?",
    ["attendance_policy.pdf"],
    "4", [],
    "Attendance", "Academic Affairs", 1
))

golden_v3.append(entry(
    "How do I document an excused absence?",
    ["attendance_policy.pdf"],
    "4", [],
    "Attendance", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What happens if I exceed the maximum number of unexcused absences?",
    ["attendance_policy.pdf"],
    "4", [],
    "Attendance", "Academic Affairs", 1
))

golden_v3.append(entry(
    "Can instructors set stricter attendance policies than the university minimum?",
    ["attendance_policy.pdf"],
    "4", [],
    "Attendance", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What happens to my grade if I stop attending class without withdrawing?",
    ["academic_regulations.pdf"],
    "1", [],
    "Attendance", "Academic Affairs", 1
))

golden_v3.append(entry(
    "How many absences are allowed for a class that meets three times per week?",
    ["academic_regulations.pdf"],
    "1", [],
    "Attendance", "Academic Affairs", 1
))

# ============================================================================
# 3. SCHOLARSHIPS (12 questions)
# ============================================================================

golden_v3.append(entry(
    "What types of scholarships are available at the university?",
    ["scholarship_guide.pdf", "financial_aid_guide.pdf"],
    "35", ["9"],
    "Scholarships", "Financial Aid", 1
))

golden_v3.append(entry(
    "What is the Presidential Scholarship and how do I qualify?",
    ["scholarship_guide.pdf"],
    "35", [],
    "Scholarships", "Financial Aid", 1
))

golden_v3.append(entry(
    "What is the Dean's Scholarship and what are the renewal requirements?",
    ["scholarship_guide.pdf"],
    "35", [],
    "Scholarships", "Financial Aid", 1
))

golden_v3.append(entry(
    "How do I apply for departmental scholarships?",
    ["scholarship_guide.pdf"],
    "35", [],
    "Scholarships", "Financial Aid", 1
))

golden_v3.append(entry(
    "What GPA do I need to maintain to keep my scholarship?",
    ["scholarship_guide.pdf"],
    "35", [],
    "Scholarships", "Financial Aid", 1
))

golden_v3.append(entry(
    "When is the scholarship application deadline?",
    ["scholarship_guide.pdf"],
    "35", [],
    "Scholarships", "Financial Aid", 1
))

golden_v3.append(entry(
    "What is the Federal Work-Study Program and how do I qualify?",
    ["work_study_program.pdf"],
    "44", [],
    "Scholarships", "Financial Aid", 1
))

golden_v3.append(entry(
    "How many hours per week can I work through work-study?",
    ["work_study_program.pdf"],
    "44", [],
    "Scholarships", "Financial Aid", 1
))

golden_v3.append(entry(
    "How do I find a work-study position on campus?",
    ["work_study_program.pdf"],
    "44", [],
    "Scholarships", "Financial Aid", 1
))

golden_v3.append(entry(
    "Is there a scholarship for transfer students?",
    ["scholarship_guide.pdf"],
    "35", [],
    "Scholarships", "Financial Aid", 1
))

golden_v3.append(entry(
    "Are there scholarships available for continuing students?",
    ["scholarship_guide.pdf"],
    "35", [],
    "Scholarships", "Financial Aid", 1
))

golden_v3.append(entry(
    "What documents are needed for a scholarship application?",
    ["scholarship_guide.pdf"],
    "35", [],
    "Scholarships", "Financial Aid", 1
))

# ============================================================================
# 4. FEES (12 questions)
# ============================================================================

# Q4 (V2)
golden_v3.append(entry(
    "What is the tuition payment deadline for the fall semester?",
    ["tuition_and_fees.pdf", "billing_calendar.pdf"],
    "20", ["5"],
    "Fees", "Bursar", 3
))

golden_v3.append(entry(
    "How much is tuition for in-state undergraduate students?",
    ["tuition_and_fees.pdf"],
    "20", [],
    "Fees", "Bursar", 1
))

golden_v3.append(entry(
    "What is the cost of tuition for out-of-state students?",
    ["tuition_and_fees.pdf"],
    "20", [],
    "Fees", "Bursar", 1
))

golden_v3.append(entry(
    "What mandatory fees do I have to pay each semester?",
    ["tuition_and_fees.pdf"],
    "20", [],
    "Fees", "Bursar", 1
))

golden_v3.append(entry(
    "How much does on-campus housing cost per semester?",
    ["tuition_and_fees.pdf"],
    "20", [],
    "Fees", "Bursar", 1
))

golden_v3.append(entry(
    "What payment methods does the university accept?",
    ["billing_calendar.pdf"],
    "5", [],
    "Fees", "Bursar", 1
))

golden_v3.append(entry(
    "Does the university offer a monthly payment plan?",
    ["billing_calendar.pdf", "tuition_and_fees.pdf"],
    "5", ["20"],
    "Fees", "Bursar", 1
))

golden_v3.append(entry(
    "What is the late payment fee for overdue tuition?",
    ["tuition_and_fees.pdf"],
    "20", [],
    "Fees", "Bursar", 1
))

golden_v3.append(entry(
    "What is the tuition refund policy if I withdraw from a course?",
    ["refund_policy.pdf"],
    "43", [],
    "Fees", "Bursar", 1
))

golden_v3.append(entry(
    "How long does it take to receive a tuition refund?",
    ["refund_policy.pdf"],
    "43", [],
    "Fees", "Bursar", 1
))

golden_v3.append(entry(
    "Are housing and meal plan charges refundable?",
    ["refund_policy.pdf"],
    "43", [],
    "Fees", "Bursar", 1
))

golden_v3.append(entry(
    "What fees are non-refundable at the university?",
    ["refund_policy.pdf"],
    "43", [],
    "Fees", "Bursar", 1
))

# ============================================================================
# 5. HOSTEL / ON-CAMPUS HOUSING (10 questions)
# ============================================================================

# Q5 (V2)
golden_v3.append(entry(
    "How do I apply for on-campus housing?",
    ["housing_guide.pdf", "residential_life_handbook.pdf"],
    "10", ["17"],
    "Hostel", "Residential Life", 1
))

golden_v3.append(entry(
    "What types of on-campus housing are available?",
    ["housing_guide.pdf"],
    "10", [],
    "Hostel", "Residential Life", 1
))

golden_v3.append(entry(
    "Is housing guaranteed for first-year students?",
    ["housing_guide.pdf"],
    "10", [],
    "Hostel", "Residential Life", 1
))

golden_v3.append(entry(
    "How much is the housing deposit and is it refundable?",
    ["housing_guide.pdf", "residential_life_handbook.pdf"],
    "10", ["17"],
    "Hostel", "Residential Life", 1
))

golden_v3.append(entry(
    "When is the housing application deadline?",
    ["housing_guide.pdf"],
    "10", [],
    "Hostel", "Residential Life", 1
))

golden_v3.append(entry(
    "How does the roommate matching system work?",
    ["residential_life_handbook.pdf", "housing_guide.pdf"],
    "17", ["10"],
    "Hostel", "Residential Life", 1
))

golden_v3.append(entry(
    "What are the quiet hours in the residence halls?",
    ["residential_life_handbook.pdf"],
    "17", [],
    "Hostel", "Residential Life", 1
))

golden_v3.append(entry(
    "Can I request a room change and when?",
    ["residential_life_handbook.pdf", "housing_guide.pdf"],
    "17", ["10"],
    "Hostel", "Residential Life", 1
))

golden_v3.append(entry(
    "What is the housing cancellation policy?",
    ["residential_life_handbook.pdf"],
    "17", [],
    "Hostel", "Residential Life", 1
))

golden_v3.append(entry(
    "What are the guest policies in on-campus housing?",
    ["residential_life_handbook.pdf"],
    "17", [],
    "Hostel", "Residential Life", 1
))

# ============================================================================
# 6. EXAMINATIONS (12 questions)
# ============================================================================

# Q11 (V2)
golden_v3.append(entry(
    "What is the policy on final exam scheduling conflicts?",
    ["exam_conflict_resolution.pdf", "exam_scheduling_policy.pdf"],
    "8", ["32"],
    "Examinations", "Registrar", 1
))

golden_v3.append(entry(
    "When is the final examination period each semester?",
    ["exam_scheduling_policy.pdf", "academic_calendar.pdf"],
    "32", ["0"],
    "Examinations", "Registrar", 1
))

golden_v3.append(entry(
    "How long are final examinations?",
    ["exam_scheduling_policy.pdf"],
    "32", [],
    "Examinations", "Registrar", 1
))

golden_v3.append(entry(
    "What happens if I miss a final exam?",
    ["exam_scheduling_policy.pdf", "exam_conflict_resolution.pdf"],
    "32", ["8"],
    "Examinations", "Registrar", 1
))

golden_v3.append(entry(
    "How do I request an alternate exam time for a conflict?",
    ["exam_conflict_resolution.pdf"],
    "8", [],
    "Examinations", "Registrar", 1
))

golden_v3.append(entry(
    "How do I appeal a course grade?",
    ["grade_appeal_policy.pdf"],
    "36", [],
    "Examinations", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What are the grounds for a grade appeal?",
    ["grade_appeal_policy.pdf"],
    "36", [],
    "Examinations", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What is the deadline for filing a grade appeal?",
    ["grade_appeal_policy.pdf"],
    "36", [],
    "Examinations", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What is the process for resolving an exam conflict?",
    ["exam_conflict_resolution.pdf"],
    "8", [],
    "Examinations", "Registrar", 1
))

golden_v3.append(entry(
    "What qualifies as an exam conflict that can be rescheduled?",
    ["exam_conflict_resolution.pdf"],
    "8", [],
    "Examinations", "Registrar", 1
))

golden_v3.append(entry(
    "How are make-up exams handled for excused absences?",
    ["exam_scheduling_policy.pdf"],
    "32", [],
    "Examinations", "Registrar", 1
))

golden_v3.append(entry(
    "Can I take a final exam early?",
    ["exam_scheduling_policy.pdf"],
    "32", [],
    "Examinations", "Registrar", 1
))

# ============================================================================
# 7. ACADEMIC CALENDAR (8 questions)
# ============================================================================

golden_v3.append(entry(
    "When does the fall semester begin and end?",
    ["academic_calendar.pdf"],
    "0", [],
    "Academic Calendar", "Registrar", 1
))

golden_v3.append(entry(
    "When are spring break and fall break?",
    ["academic_calendar.pdf"],
    "0", [],
    "Academic Calendar", "Registrar", 1
))

golden_v3.append(entry(
    "When is the last day to add or drop courses without penalty?",
    ["academic_calendar.pdf", "registration_guidelines.pdf"],
    "0", ["16"],
    "Academic Calendar", "Registrar", 1
))

golden_v3.append(entry(
    "When are summer sessions held?",
    ["academic_calendar.pdf"],
    "0", [],
    "Academic Calendar", "Registrar", 1
))

golden_v3.append(entry(
    "When is the last day to withdraw from courses in the spring?",
    ["academic_calendar.pdf"],
    "0", [],
    "Academic Calendar", "Registrar", 1
))

golden_v3.append(entry(
    "When are final grades posted?",
    ["academic_calendar.pdf"],
    "0", [],
    "Academic Calendar", "Registrar", 1
))

golden_v3.append(entry(
    "When does registration begin for the spring semester?",
    ["academic_calendar.pdf"],
    "0", [],
    "Academic Calendar", "Registrar", 1
))

golden_v3.append(entry(
    "When is commencement each year?",
    ["academic_calendar.pdf"],
    "0", [],
    "Academic Calendar", "Registrar", 1
))

# ============================================================================
# 8. ACADEMIC POLICIES (20 questions — expanded from 6)
# ============================================================================

# Q2 (V2) — Course drop deadline
golden_v3.append(entry(
    "What is the deadline for dropping a course without academic penalty?",
    ["academic_calendar.pdf", "registration_guidelines.pdf", "course_withdrawal_policy.pdf", "academic_regulations.pdf"],
    "0", ["1", "6", "16"],
    "Academic Policies", "Registrar", 1
))

# Q3 (V2) — SAP
golden_v3.append(entry(
    "What are the requirements for satisfactory academic progress?",
    ["academic_standing_policy.pdf", "student_handbook.pdf"],
    "3", ["18"],
    "Academic Policies", "Academic Affairs", 1
))

# Q8 (V2) — Credits to graduate
golden_v3.append(entry(
    "How many credits are required to graduate with a bachelor's degree?",
    ["undergraduate_catalog_2023-2024.pdf", "degree_requirements.pdf", "academic_catalog.pdf"],
    "30", ["23", "24"],
    "Academic Policies", "Registrar", 1
))

# Q9 (V2) — Late assignment policy
golden_v3.append(entry(
    "What is the policy on late assignment submissions?",
    ["late_assignment_policy.pdf", "course_syllabus_guidelines.pdf", "academic_integrity_policy.pdf"],
    "12", ["28", "25"],
    "Academic Policies", "Academic Affairs", 1
))

# Q10 (V2) — Declaring a minor
golden_v3.append(entry(
    "What are the requirements for declaring a minor?",
    ["declaration_of_minor_form.pdf", "academic_programs_catalog.pdf"],
    "29", ["26"],
    "Academic Policies", "Registrar", 1
))

# Q12 (V2) — Academic probation
golden_v3.append(entry(
    "What is the policy on academic probation?",
    ["academic_standing_policy.pdf", "student_handbook.pdf"],
    "3", ["18"],
    "Academic Policies", "Academic Affairs", 1
))

# NEW
golden_v3.append(entry(
    "What GPA is required for good academic standing?",
    ["academic_standing_policy.pdf", "student_handbook.pdf"],
    "3", ["18"],
    "Academic Policies", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What is the minimum credit completion rate for satisfactory progress?",
    ["academic_standing_policy.pdf"],
    "3", [],
    "Academic Policies", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What happens if I am placed on academic warning?",
    ["academic_standing_policy.pdf"],
    "3", [],
    "Academic Policies", "Academic Affairs", 1
))

golden_v3.append(entry(
    "How do I petition for reinstatement after academic suspension?",
    ["academic_reinstatement.pdf"],
    "2", [],
    "Academic Policies", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What is the course withdrawal policy and deadlines?",
    ["course_withdrawal_policy.pdf", "academic_regulations.pdf"],
    "6", ["1"],
    "Academic Policies", "Registrar", 1
))

golden_v3.append(entry(
    "What is the difference between dropping and withdrawing from a course?",
    ["course_withdrawal_policy.pdf"],
    "6", [],
    "Academic Policies", "Registrar", 1
))

golden_v3.append(entry(
    "What constitutes academic dishonesty according to university policy?",
    ["academic_integrity_policy.pdf", "student_code_of_conduct.pdf"],
    "25", ["37"],
    "Academic Policies", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What are the penalties for plagiarism?",
    ["academic_integrity_policy.pdf"],
    "25", [],
    "Academic Policies", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What is the process for reporting an academic integrity violation?",
    ["academic_integrity_policy.pdf"],
    "25", [],
    "Academic Policies", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What are the consequences of multiple academic integrity violations?",
    ["academic_integrity_policy.pdf"],
    "25", [],
    "Academic Policies", "Academic Affairs", 1
))

golden_v3.append(entry(
    "What types of conduct are prohibited under the Student Code of Conduct?",
    ["student_code_of_conduct.pdf"],
    "37", [],
    "Academic Policies", "Student Affairs", 1
))

golden_v3.append(entry(
    "What sanctions can be imposed for violating the Code of Conduct?",
    ["student_code_of_conduct.pdf"],
    "37", [],
    "Academic Policies", "Student Affairs", 1
))

golden_v3.append(entry(
    "How do I declare or change my major?",
    ["major_declaration_policy.pdf", "academic_programs_catalog.pdf"],
    "14", ["26"],
    "Academic Policies", "Registrar", 1
))

golden_v3.append(entry(
    "What are the requirements for transferring credits from another institution?",
    ["transfer_credit_policy.pdf"],
    "19", [],
    "Academic Policies", "Registrar", 1
))

# ============================================================================
# 9. STUDENT SERVICES (25 questions — expanded from 3)
# ============================================================================

# Q6 (V2) — Library hours
golden_v3.append(entry(
    "What are the library hours during finals week?",
    ["library_hours.pdf", "library_services.pdf", "student_handbook.pdf"],
    "33", ["13", "18"],
    "Student Services", "Library", 1
))

# Q7 (V2) — Disability accommodations
golden_v3.append(entry(
    "What is the process for requesting disability accommodations?",
    ["disability_services_guide.pdf", "student_handbook.pdf"],
    "31", ["18"],
    "Student Services", "Disability Services", 1
))

# NEW
golden_v3.append(entry(
    "What are the regular operating hours of the university library?",
    ["library_hours.pdf", "library_services.pdf"],
    "33", ["13"],
    "Student Services", "Library", 1
))

golden_v3.append(entry(
    "What tutoring services are available at the Academic Success Center?",
    ["tutoring_services.pdf", "academic_services_guide.pdf"],
    "21", ["27"],
    "Student Services", "Academic Services", 1
))

golden_v3.append(entry(
    "How do I schedule a tutoring appointment?",
    ["tutoring_services.pdf"],
    "21", [],
    "Student Services", "Academic Services", 1
))

golden_v3.append(entry(
    "What types of mental health services are available to students?",
    ["mental_health_resources.pdf"],
    "15", [],
    "Student Services", "Health", 1
))

golden_v3.append(entry(
    "How do I access crisis mental health support?",
    ["mental_health_resources.pdf"],
    "15", [],
    "Student Services", "Health", 1
))

golden_v3.append(entry(
    "What immunizations are required before enrolling?",
    ["immunization_policy.pdf"],
    "11", [],
    "Student Services", "Health", 1
))

golden_v3.append(entry(
    "Can I get an exemption from immunization requirements?",
    ["immunization_policy.pdf"],
    "11", [],
    "Student Services", "Health", 1
))

golden_v3.append(entry(
    "How do I register for courses each semester?",
    ["registration_guidelines.pdf"],
    "16", [],
    "Student Services", "Registrar", 1
))

golden_v3.append(entry(
    "What services does the Registrar's Office provide?",
    ["registrar_office_guide.pdf"],
    "34", [],
    "Student Services", "Registrar", 1
))

golden_v3.append(entry(
    "How do I request an official transcript?",
    ["registrar_office_guide.pdf"],
    "34", [],
    "Student Services", "Registrar", 1
))

golden_v3.append(entry(
    "What career services are available to students?",
    ["career_development_guide.pdf"],
    "38", [],
    "Student Services", "Career Development", 1
))

golden_v3.append(entry(
    "How do I access the Handshake job portal?",
    ["career_development_guide.pdf"],
    "38", [],
    "Student Services", "Career Development", 1
))

golden_v3.append(entry(
    "When are the career fairs held?",
    ["career_development_guide.pdf"],
    "38", [],
    "Student Services", "Career Development", 1
))

golden_v3.append(entry(
    "How do I contact University Police in an emergency?",
    ["campus_safety_guide.pdf"],
    "39", [],
    "Student Services", "Safety", 1
))

golden_v3.append(entry(
    "What is the campus safety escort service?",
    ["campus_safety_guide.pdf"],
    "39", [],
    "Student Services", "Safety", 1
))

golden_v3.append(entry(
    "How do I report a crime on campus?",
    ["campus_safety_guide.pdf"],
    "39", [],
    "Student Services", "Safety", 1
))

golden_v3.append(entry(
    "What services are available for international students?",
    ["international_student_services.pdf"],
    "40", [],
    "Student Services", "International", 1
))

golden_v3.append(entry(
    "What is Optional Practical Training and how do I apply?",
    ["international_student_services.pdf"],
    "40", [],
    "Student Services", "International", 1
))

golden_v3.append(entry(
    "What is the minimum enrollment requirement for international students?",
    ["international_student_services.pdf"],
    "40", [],
    "Student Services", "International", 1
))

golden_v3.append(entry(
    "What IT support services are available on campus?",
    ["it_services_guide.pdf"],
    "42", [],
    "Student Services", "IT", 1
))

golden_v3.append(entry(
    "How do I connect to the campus WiFi network?",
    ["it_services_guide.pdf"],
    "42", [],
    "Student Services", "IT", 1
))

golden_v3.append(entry(
    "What printing services are available for students?",
    ["it_services_guide.pdf"],
    "42", [],
    "Student Services", "IT", 1
))

golden_v3.append(entry(
    "How do I get help with technology issues on campus?",
    ["it_services_guide.pdf"],
    "42", [],
    "Student Services", "IT", 1
))

# ============================================================================
# WRITE OUTPUT
# ============================================================================

with open("evaluation/corpus/REAL_GOLDEN_SET_V3.json", "w") as f:
    json.dump(golden_v3, f, indent=2)

# Summary
cats = {}
for e in golden_v3:
    c = e["category"]
    cats[c] = cats.get(c, 0) + 1

print(f"\n=== REAL_GOLDEN_SET_V3.json ===")
print(f"Total questions: {len(golden_v3)}")
for c, n in sorted(cats.items()):
    print(f"  {c}: {n}")
