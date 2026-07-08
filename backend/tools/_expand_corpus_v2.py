"""
Corpus Expansion Script — Sprint 3, Phase 3
Generates 20 new documents (Round 1: 11 P0 + 9 P1), extends chunk mapping,
re-seeds Qdrant, and updates the golden set.
"""
import json
import os
import sys
import logging

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
os.environ.setdefault("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/slm")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("QDRANT_URL", "http://localhost:6333")
os.environ.setdefault("TEMPORAL_HOST", "localhost:7233")
os.environ.setdefault("JWT_SECRET", "eval-session-secret-key-not-for-production")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

CHUNK_MAPPING_PATH = "evaluation/corpus/chunk_mapping.json"
EXTENDED_MAPPING_PATH = "evaluation/corpus/chunk_mapping_extended.json"
QDRANT_PATH = "evaluation/corpus/qdrant_storage"

# ============================================================================
# NEW DOCUMENT DEFINITIONS (Round 1: 11 P0 + 9 P1)
# Each entry: (document_name, text)
# Text follows the same style as existing documents in chunk_mapping.json
# ============================================================================

NEW_DOCUMENTS = [
    # --- P0 documents (already expected in V2 golden set) ---
    (
        "academic_catalog.pdf",
        """University Academic Catalog 2023-2024

Mission Statement

The University of Technology is committed to providing accessible, rigorous, and transformative education that prepares students for leadership and service in a global society.

Accreditation

The university is accredited by the Higher Learning Commission. All academic programs are reviewed regularly to ensure compliance with accreditation standards.

Undergraduate Programs

The university offers over 60 undergraduate majors across six colleges: College of Arts and Sciences, College of Engineering and Computer Science, College of Business, College of Education, College of Health Sciences, and College of Fine Arts.

Each undergraduate program requires completion of the General Education Core curriculum, which totals 42 credit hours. The core includes courses in English composition, mathematics, natural sciences, social sciences, humanities, and diversity studies.

Graduation Requirements

To earn a bachelor's degree, students must complete a minimum of 120 credit hours with a cumulative GPA of 2.0 or higher. At least 30 credit hours must be completed in residence at the university. All major requirements must be satisfied with a grade of C or better.

Graduate Programs

The university offers master's degrees in Business Administration, Computer Science, Education, Engineering, Nursing, and Public Health. Doctoral programs are offered in Computer Science, Education, and Nursing. Graduate admission requires a bachelor's degree from an accredited institution with a minimum GPA of 3.0.

Academic Programs

Each college publishes detailed program requirements including required courses, elective options, and recommended sequences. Students should consult the program-specific section of this catalog and meet with their academic advisor to plan their course of study.

Course Numbering System

Courses numbered 1000-2999 are lower-division undergraduate courses. Courses numbered 3000-4999 are upper-division undergraduate courses. Courses numbered 5000-6999 are graduate courses. Courses numbered 7000 and above are doctoral-level courses.

Academic Year Structure

The academic year consists of two semesters (fall and spring) and two summer sessions. Fall semester runs from late August to mid-December. Spring semester runs from mid-January to early May. Summer sessions run from May through August.

This catalog is effective for the 2023-2024 academic year. The university reserves the right to change programs, policies, and fees as necessary. Students are bound by the requirements of the catalog in effect at the time of their matriculation, provided they maintain continuous enrollment."""
    ),
    (
        "academic_integrity_policy.pdf",
        """University Academic Integrity Policy

Purpose

Academic integrity is fundamental to the mission of the University of Technology. This policy defines academic dishonesty and outlines the procedures for addressing violations. All members of the university community are expected to uphold the highest standards of academic honesty.

Definitions of Academic Dishonesty

Plagiarism: Presenting the words, ideas, or work of another as one's own without proper attribution. This includes copying text from sources without quotation marks and citation, submitting purchased or downloaded papers, and paraphrasing without acknowledgment.

Cheating: Using unauthorized materials, devices, or assistance during examinations or assignments. This includes looking at another student's exam, using notes or electronic devices during closed-book exams, and collaborating on individual assignments.

Fabrication: Falsifying data, information, or citations in academic work. This includes inventing research data, citing sources that were not consulted, and creating false records of attendance or participation.

Multiple Submission: Submitting the same work for credit in more than one course without the prior permission of both instructors.

Unauthorized Assistance: Obtaining help from others beyond what is permitted by the instructor for a given assignment.

Facilitating Dishonesty: Helping another student commit an act of academic dishonesty.

Procedures for Reporting Violations

Faculty members who suspect a violation must gather evidence and schedule a meeting with the student within ten business days of discovery. During the meeting, the faculty member presents the evidence and the student is given an opportunity to respond.

If the faculty member determines that a violation occurred, they may impose academic sanctions including a reduced grade on the assignment, a failing grade for the assignment, or a failing grade for the course. The faculty member must submit a written report to the Academic Integrity Committee.

Appeals Process

Students may appeal faculty determinations to the Academic Integrity Committee. The appeal must be submitted in writing within fifteen business days of the faculty member's decision. The committee reviews the case and may uphold, modify, or overturn the faculty member's decision.

Records of Violations

First violations result in a written warning placed in the student's confidential file. Second violations result in academic probation for one semester. Third violations may result in suspension or expulsion from the university.

Students who receive a failing grade in a course due to academic dishonesty may not withdraw from the course after the violation is reported."""
    ),
    (
        "academic_programs_catalog.pdf",
        """University Academic Programs Catalog 2023-2024

Programs of Study

The university offers a comprehensive range of academic programs designed to meet the educational and career goals of a diverse student body. This catalog provides detailed information about majors, minors, concentrations, and certificate programs.

Minors

A minor is a secondary field of study that typically requires 18-24 credit hours. Students may declare a minor in any discipline that offers one, provided they meet any prerequisites. Minors are recorded on the transcript upon completion of the minor requirements.

Available Minors: Accounting, Anthropology, Art History, Biology, Chemistry, Communication, Creative Writing, Cybersecurity, Data Science, Economics, Environmental Studies, Film Studies, French, Geography, German, History, International Studies, Journalism, Latin American Studies, Linguistics, Mathematics, Music, Philosophy, Physics, Political Science, Psychology, Public Health, Religious Studies, Sociology, Spanish, Statistics, Theatre Arts, Women's and Gender Studies.

Requirements for Declaring a Minor

Students must submit a declaration of minor form through the Student Portal. The form requires the student's name, ID number, major, intended minor, and approval from the department chair of the minor program. Students must have a minimum GPA of 2.5 to declare a minor. Some minors have additional requirements such as prerequisite courses or a minimum grade in specific courses.

Students may declare a minor at any time after completing 30 credit hours. The minor must be declared before the start of the student's final semester.

Certificate Programs

Certificate programs are focused sets of courses that provide specialized knowledge in a particular area. Certificates typically require 12-18 credit hours and may be completed independently or in conjunction with a degree program.

Available Certificates: Applied Data Analytics, Digital Marketing, Entrepreneurship, Grant Writing, Healthcare Management, Human Resources Management, Nonprofit Management, Project Management, Public Speaking, Social Media Management, Technical Writing, TESOL.

Interdisciplinary Programs

The university encourages interdisciplinary study through combined majors, dual degree programs, and interdisciplinary minors. Students interested in creating an individualized interdisciplinary major may propose a plan through the College of Arts and Sciences Dean's Office.

Pre-Professional Programs

Pre-law and pre-health advising is available through the Center for Academic and Career Development. Pre-medical students should complete prerequisite courses in biology, chemistry, physics, and mathematics regardless of their chosen major."""
    ),
    (
        "academic_services_guide.pdf",
        """University Academic Services Guide

Academic Success Center

The Academic Success Center provides comprehensive support services to help students achieve their academic goals. Services include tutoring, academic coaching, study skills workshops, and supplemental instruction. The center is located on the first floor of the Student Services Building.

Writing Center

The Writing Center offers free writing support for students at any stage of the writing process. Trained writing consultants help with brainstorming, outlining, drafting, revising, and citing sources. Appointments are available in person and online. The Writing Center is open Monday through Thursday from 9:00 AM to 7:00 PM and Friday from 9:00 AM to 3:00 PM.

Math Lab

The Math Lab provides drop-in tutoring for mathematics courses from college algebra through advanced calculus and statistics. The lab is staffed by upper-division mathematics majors and graduate students. Calculators and textbooks are available for in-lab use. The Math Lab is open Monday through Thursday from 8:00 AM to 8:00 PM, Friday from 8:00 AM to 5:00 PM, and Sunday from 1:00 PM to 5:00 PM.

Supplemental Instruction

Supplemental Instruction sessions are peer-led study sessions for historically challenging courses. Sessions are free and open to all students enrolled in the course. Attendance is voluntary but strongly encouraged. Sessions meet two to three times per week throughout the semester.

Academic Coaching

Academic coaches work one-on-one with students to develop effective learning strategies, time management skills, and study techniques. Students may schedule up to six coaching sessions per semester. Coaching is available for students on academic warning or probation, as well as any student seeking to improve their academic performance.

Workshops

The center offers workshops throughout the semester on topics including time management, note-taking, test preparation, reading strategies, and stress management. Workshops are free and do not require registration.

Disability Support Services

The Disability Support Services office coordinates accommodations and support services for students with documented disabilities. Services include extended time on exams, note-taking assistance, sign language interpretation, accessible textbooks, and classroom accommodations. Students must register with the office and provide documentation of their disability to receive accommodations. The office is located in Room 210 of the Student Services Building and is open Monday through Friday from 8:00 AM to 5:00 PM."""
    ),
    (
        "course_syllabus_guidelines.pdf",
        """University Course Syllabus Guidelines

Purpose

These guidelines establish the minimum standards for course syllabi at the University of Technology. All instructors must distribute a syllabus for each course during the first week of classes. The syllabus serves as a contract between the instructor and students, outlining course expectations, policies, and requirements.

Required Syllabus Components

Each syllabus must include the following elements:

Course Information: Course number, title, credit hours, meeting times, location, and semester.

Instructor Information: Name, office location, office hours, email address, and phone number.

Course Description: A brief description of the course content, learning objectives, and prerequisites.

Learning Outcomes: At least three measurable learning outcomes that students will achieve by completing the course.

Required Materials: Textbooks, software, supplies, and any other required materials with estimated costs.

Grading Policy: A clear breakdown of how final grades are determined, including the weight of assignments, exams, participation, and other components. The grading scale must be specified.

Attendance Policy: The course-specific attendance policy, which must be consistent with the university's minimum attendance requirement of 75%. Instructors may impose stricter requirements.

Late Work Policy: The policy for late submissions, which must be consistent with the university's late assignment policy unless the instructor adopts a more lenient approach.

Academic Integrity Statement: A statement reminding students of the university's Academic Integrity Policy and the consequences of violations.

Accommodations Statement: A statement informing students with disabilities about the process for requesting accommodations through Disability Support Services.

Course Schedule: A tentative schedule of topics, readings, assignments, and exam dates.

Additional Recommended Components

Communication Policy: How and when the instructor will respond to student emails and messages.

Classroom Behavior Expectations: Guidelines for respectful participation and electronic device usage.

Extra Credit Policy: Whether extra credit is available and under what conditions.

Changes to the Syllabus

Instructors may make reasonable changes to the syllabus during the semester. Changes must be announced in class and communicated in writing. Significant changes that affect grading or course requirements require the approval of the department chair.

Syllabus Distribution

Syllabi must be distributed by the end of the first week of classes. Syllabi should be posted on the learning management system and provided in print to students who request a paper copy. Departments may require instructors to submit an electronic copy of the syllabus for record keeping."""
    ),
    (
        "declaration_of_minor_form.pdf",
        """University Declaration of Minor Form

Minor Declaration Process

Students wishing to declare a minor must complete the following steps:

Step 1: Review the requirements for the intended minor in the Academic Programs Catalog. Each minor has specific course requirements, credit hour minimums, and any prerequisite courses.

Step 2: Meet with your academic advisor to discuss how the minor fits into your degree plan. Your advisor will help ensure the minor requirements can be completed within your expected graduation timeline.

Step 3: Complete the Declaration of Minor Form through the Student Portal. You will need to provide your student ID number, your current major, and the name of the minor you wish to declare.

Step 4: The form is automatically routed to the department chair of the minor program for approval. The department chair verifies that you meet any GPA or prerequisite requirements.

Step 5: Once approved, the minor is added to your academic record. You will receive a confirmation email from the Registrar's Office.

Eligibility Requirements

To declare a minor, students must meet the following requirements:
- Completed at least 30 credit hours
- Minimum cumulative GPA of 2.5
- In good academic standing (not on probation or suspension)
- No registration holds that would prevent processing

Deadlines

Minors must be declared before the start of the student's final semester. Minors declared during the final semester will be processed but may affect graduation timeline.

Credit Requirements

Most minors require 18-24 credit hours. At least 9 credit hours must be unique to the minor and not counted toward the student's major or general education requirements. At least 6 credit hours must be completed at the upper-division level.

Completion

Upon completion of the minor requirements, the minor is recorded on the student's transcript. Minors are not listed on diplomas. Students should verify with their academic advisor that all minor requirements have been met before applying for graduation.

Changing or Removing a Minor

Students may change or remove a declared minor by submitting a new declaration form. Removing a minor requires only advisor approval, not department chair approval."""
    ),
    (
        "degree_requirements.pdf",
        """University Degree Requirements

Bachelor's Degree Requirements

All candidates for a bachelor's degree must satisfy the following requirements:

Credit Hour Requirement: A minimum of 120 semester credit hours must be completed. Some programs require more than 120 credit hours.

Grade Point Average: A minimum cumulative GPA of 2.0 on a 4.0 scale.

Residency Requirement: At least 30 credit hours must be completed at the University of Technology. At least 12 of these must be in the student's major. At least 6 must be in upper-division courses in the major.

Major Requirements: All requirements specified by the student's major department must be satisfied with a grade of C or better in each required course.

General Education Requirements: All 42 credit hours of the General Education Core must be completed. General Education includes courses in English composition, mathematics, natural sciences, social sciences, humanities, and diversity studies.

Writing Intensive Requirement: At least two writing intensive courses must be completed with a grade of C or better.

Upper-Division Requirement: At least 42 credit hours must be at the 3000-level or above.

Application for Graduation

Students must submit an application for graduation through the Student Portal by the published deadline. Fall graduates must apply by September 15. Spring graduates must apply by February 15. Summer graduates must apply by June 1.

Late applications are accepted with a $50 late fee up to the start of finals week. Applications submitted after finals week will be processed for the following semester.

Graduation Check

The Registrar's Office conducts a graduation check after the application is submitted. The check verifies that all degree requirements have been met or are in progress. Any deficiencies are communicated to the student and their advisor. Students with deficiencies have until the end of the semester to resolve them.

Graduation Ceremony

The university holds commencement ceremonies in December and May. Students who complete requirements in the summer may participate in either the preceding May ceremony or the following December ceremony. Cap and gown orders must be placed at least four weeks before the ceremony.

Diplomas

Diplomas are mailed approximately six to eight weeks after the end of the semester. Replacement diplomas may be ordered through the Registrar's Office for a fee of $35."""
    ),
    (
        "disability_services_guide.pdf",
        """University Disability Services Guide

Office of Disability Support Services

The Office of Disability Support Services is committed to ensuring equal access to all university programs, services, and activities for students with disabilities. The office coordinates reasonable accommodations and support services in accordance with the Americans with Disabilities Act and Section 504 of the Rehabilitation Act.

Registration Process

Students seeking accommodations must register with the Disability Support Services office. The registration process includes:

1. Submit an online application through the Disability Services portal.
2. Provide current documentation of your disability from a qualified professional. Documentation must include the diagnosis, functional limitations, and recommended accommodations.
3. Schedule an intake meeting with a Disability Services coordinator to discuss your needs and develop an accommodation plan.

Documentation Guidelines

Documentation must be current (within the last three years for most disabilities, within the last year for psychiatric disabilities and ADHD). Documentation must be from a licensed professional qualified to diagnose the specific disability. The cost of obtaining documentation is the student's responsibility.

Types of Accommodations

Academic accommodations may include extended time on examinations, reduced-distraction testing environments, note-taking assistance, sign language interpreters, captioning services, accessible textbooks in alternative formats, and priority registration.

Physical accommodations may include accessible classroom locations, assistive technology, ergonomic furniture, and parking accommodations.

Housing accommodations may include single rooms, accessible rooms, service animal accommodations, and emotional support animal requests.

Housing accommodation requests must be submitted by March 1 for the following academic year.

Rights and Responsibilities

Students have the right to equal access to educational opportunities, to request accommodations without retaliation, and to appeal accommodation decisions.

Students are responsible for self-identifying their need for accommodations, providing current documentation, meeting with Disability Services each semester to discuss accommodation needs, and notifying the office promptly if accommodations are not being provided effectively.

Grievance Procedure

Students who believe their accommodation needs are not being met may file a grievance with the Disability Services office. The grievance will be reviewed by the ADA Coordinator, who will respond within 15 business days. Students may appeal the coordinator's decision to the Vice President for Student Affairs."""
    ),
    (
        "exam_scheduling_policy.pdf",
        """University Final Exam Scheduling Policy

Purpose

This policy governs the scheduling of final examinations at the University of Technology. The policy ensures that all students have adequate time to prepare for and complete their final examinations in a fair and equitable manner.

Exam Period

Final examinations are held during the last week of each semester according to the published final examination schedule. The fall semester exam period is typically the first full week of December. The spring semester exam period is typically the first full week of May. Summer session exams are held on the last day of each session.

Exam Schedule

The final examination schedule is published by the Registrar's Office at least six weeks before the start of the exam period. Each course's exam time is determined by the course's meeting time during the regular semester. Courses that meet Monday, Wednesday, Friday have exams on Monday, Wednesday, or Friday of exam week. Courses that meet Tuesday, Thursday have exams on Tuesday or Thursday of exam week.

Evening courses hold exams during their regularly scheduled class time during exam week. Online courses may have asynchronous exams or scheduled proctored exams as specified in the course syllabus.

Exam Duration

Final examinations are two hours in length unless otherwise specified in the course syllabus. Exams begin at the times listed in the published schedule. Students arriving more than 30 minutes late may be denied entry at the instructor's discretion.

Conflicting Exams

Students with three or more exams on the same calendar day may request a resolution through the Exam Conflict Resolution Policy. Students with two exams scheduled at the same time may also request a resolution. Requests must be submitted at least two weeks before the exam period.

Make-Up Exams

Make-up exams are permitted only for documented medical emergencies, death of an immediate family member, or university-sponsored activities. Requests for make-up exams must be submitted to the instructor within 48 hours of the missed exam. Documentation must be provided.

Early Exams

Early exams are not permitted except in extraordinary circumstances approved by the dean of the student's college. Early exam requests must be submitted at least four weeks before the exam period. Early exams are scheduled at the convenience of the instructor and department."""
    ),
    (
        "library_hours.pdf",
        """University Library Hours of Operation

Regular Semester Hours

Monday through Thursday: 7:30 AM to midnight
Friday: 7:30 AM to 9:00 PM
Saturday: 9:00 AM to 9:00 PM
Sunday: 10:00 AM to midnight

Extended Hours

During midterm and final examination periods, the library extends its operating hours.

Midterm Extended Hours: Monday through Thursday: 7:30 AM to 2:00 AM; Friday: 7:30 AM to midnight; Saturday: 9:00 AM to midnight; Sunday: 10:00 AM to 2:00 AM.

Finals Week Extended Hours: The library is open 24 hours a day from Monday at 7:30 AM through Friday at 9:00 PM during finals week. Saturday and Sunday hours follow the regular schedule.

Summer Session Hours

Monday through Thursday: 8:00 AM to 9:00 PM
Friday: 8:00 AM to 6:00 PM
Saturday: 10:00 AM to 6:00 PM
Sunday: Closed

Intersession and Break Hours

During semester breaks and university holidays, the library operates on a reduced schedule. Hours are posted at the library entrance and on the library website at least two weeks before each break. The library is closed on major holidays including New Year's Day, Memorial Day, Independence Day, Labor Day, Thanksgiving Day, and Christmas Day.

Special Collections Hours

The Special Collections and Archives department is open Monday through Friday from 9:00 AM to 5:00 PM by appointment only. Researchers should contact the department at least 48 hours in advance.

Holiday Closings

The library is closed on the following holidays: New Year's Day (January 1), Martin Luther King Jr. Day (third Monday in January), Memorial Day (last Monday in May), Independence Day (July 4), Labor Day (first Monday in September), Thanksgiving Day (fourth Thursday in November), and Christmas Day (December 25).

The library closes early at 5:00 PM on the day before Thanksgiving and New Year's Eve.

Contact Information

Library Circulation Desk: 555-0200
Library Reference Desk: 555-0201
Library Website: library.university.edu

Changes to hours are posted on the library website and at the library entrance. Students are encouraged to check the website before visiting, especially during holidays and inclement weather."""
    ),
    (
        "registrar_office_guide.pdf",
        """University Registrar's Office Guide

About the Registrar's Office

The Registrar's Office maintains the integrity of academic records, manages course registration, coordinates the academic calendar, and provides a range of services to students, faculty, and staff. The office is located in the Administration Building, Room 100.

Services Offered

Registration and Enrollment: The office manages course registration, enrollment verification, and waitlist processing. Students may register for courses through the Student Information System during designated registration periods.

Academic Records: The office maintains official academic transcripts, degree audits, and enrollment certifications. Transcripts may be ordered online through the National Student Clearinghouse. Official transcripts cost $10 per copy. Unofficial transcripts are available at no charge through the Student Portal.

Degree Conferral: The office processes graduation applications, conducts degree audits, and certifies degree completion. Diplomas are ordered through the office and mailed approximately six to eight weeks after the semester ends.

Transfer Credit Evaluation: The office evaluates official transcripts from other institutions and determines course equivalencies. Transfer credit evaluations are completed within four to six weeks.

Veteran Certification: The office certifies enrollment for veterans and eligible dependents receiving VA educational benefits.

Name and Address Changes: Students may update their legal name, preferred name, and address through the Student Portal. Legal name changes require documentation such as a marriage certificate or court order.

FERPA Compliance

The Registrar's Office ensures compliance with the Family Educational Rights and Privacy Act. Students have the right to inspect their education records, request amendment of inaccurate records, and control disclosure of personally identifiable information.

Students may file a FERPA nondisclosure request to prevent the release of directory information. Directory information includes name, address, email, phone number, dates of attendance, degrees and awards, and enrollment status.

Contact Information

Location: Administration Building, Room 100
Phone: 555-0300
Email: registrar@university.edu
Hours: Monday through Friday, 8:00 AM to 5:00 PM
Extended hours (Wednesday): 8:00 AM to 7:00 PM during registration periods."""
    ),

    # --- P1 documents (enable new categories) ---
    (
        "scholarship_guide.pdf",
        """University Scholarship Guide 2023-2024

Types of Scholarships

The University of Technology offers a variety of merit-based and need-based scholarships to support student success. Scholarships are gift aid that does not need to be repaid.

Presidential Scholarship: Full tuition for students with a high school GPA of 3.8 or higher and standardized test scores in the top 10 percent nationally. Renewable for four years with a minimum 3.5 GPA.

Dean's Scholarship: $10,000 per year for students with a GPA of 3.5 or higher and test scores in the top 20 percent nationally. Renewable with a minimum 3.3 GPA.

University Scholarship: $5,000 per year for students with a GPA of 3.0 or higher. Renewable with a minimum 3.0 GPA.

Departmental Scholarships: Varying amounts awarded by individual academic departments. Criteria vary by department and may include major, GPA, and extracurricular involvement.

Transfer Scholarship: $3,000 per year for transfer students with a minimum 3.5 GPA from their previous institution.

Continuing Student Scholarships: Various scholarships available to currently enrolled students, including the Leadership Scholarship, Community Service Scholarship, and Diversity Scholarship. Awards range from $1,000 to $5,000.

Application Process

Incoming freshmen are automatically considered for merit-based scholarships when they submit their admissions application by the priority deadline. No separate scholarship application is required for the Presidential, Dean's, and University scholarships.

Departmental and continuing student scholarships require a separate application through the Scholarship Portal. The general scholarship application opens on October 1 and closes on March 1 for the following academic year.

Application Requirements

Most scholarship applications require:
- Completed online application form
- Personal statement or essay
- Letters of recommendation (1-2)
- Current resume or activities list
- Official transcripts

Some scholarships may require additional materials such as portfolios, audition recordings, or interviews.

Renewal Criteria

To maintain scholarship eligibility, students must:
- Maintain the minimum GPA specified for their scholarship
- Enroll full-time (12+ credit hours per semester)
-Make satisfactory academic progress toward their degree
- Complete the FAFSA each year (for need-based scholarships)

Scholarships are renewable for up to eight semesters for students entering as freshmen and up to four semesters for transfer students.

Scholarship Disbursement

Scholarships are credited directly to the student's account and applied to tuition and fees first. Any remaining funds are disbursed to the student through direct deposit. Scholarships are divided equally between fall and spring semesters."""
    ),
    (
        "grade_appeal_policy.pdf",
        """University Grade Appeal Policy

Purpose

This policy provides a process for students to appeal final course grades when they believe a grade was assigned in error, based on arbitrary or capricious evaluation, or resulted from procedural irregularity.

Grounds for Appeal

A grade appeal may be filed on one or more of the following grounds:
- The grade was based on an error in calculating or recording the grade
- The grade was based on arbitrary or capricious evaluation, meaning the instructor applied standards different from those stated in the syllabus or applied standards inconsistently
- The grade was based on criteria not stated in the course syllabus
- The grade resulted from discrimination or harassment prohibited by university policy

Grade appeals may not be based on disagreements with the instructor's professional judgment about the quality of work, disputes about assignment weights that were clearly stated in the syllabus, or claims of insufficient feedback or instruction.

Timeline

Grade appeals must be filed within 30 calendar days of the date the grade was posted. Appeals submitted after this deadline are not considered except in extraordinary circumstances.

Appeal Process

Step 1: Meet with the instructor. Within 10 calendar days of discovering the disputed grade, the student must first attempt to resolve the matter with the course instructor. The student should present their concerns and any supporting evidence.

Step 2: Submit a formal appeal to the department chair. If the matter is not resolved in Step 1, the student submits a written appeal to the department chair within 10 calendar days of the Step 1 meeting. The appeal must include the course name and number, semester, instructor name, the grade received, the grade the student believes should have been received, the specific grounds for appeal, and supporting evidence.

Step 3: Department chair review. The department chair reviews the appeal and may consult with the instructor and the student. The chair issues a written decision within 15 business days. The chair may uphold the grade, recommend a grade change, or recommend a resolution such as additional review of the work.

Step 4: Appeal to the college dean. Either party may appeal the department chair's decision to the college dean within 10 business days. The dean reviews the case and issues a final decision within 15 business days.

Step 5: Appeal to the Academic Appeals Committee. In exceptional circumstances, either party may appeal the dean's decision to the Academic Appeals Committee. The committee's decision is final.

Grade Changes

If a grade change is approved, the Registrar's Office processes the change and notifies the student. Grade changes must be processed within one academic year of the original grade posting. After one year, grades may not be changed except to correct administrative errors."""
    ),
    (
        "student_code_of_conduct.pdf",
        """University Student Code of Conduct

Preamble

The University of Technology is committed to maintaining a safe, respectful, and inclusive community that supports the educational mission of the institution. This Code of Conduct establishes the standards of behavior expected of all students and the procedures for addressing violations.

Jurisdiction

This code applies to all students enrolled at the university, including part-time, full-time, and non-degree students. The code applies to conduct that occurs on university premises, at university-sponsored events, and off-campus conduct that adversely affects the university community.

Prohibited Conduct

The following behaviors are prohibited and subject to disciplinary action:

Academic Dishonesty: Plagiarism, cheating, fabrication, multiple submission, unauthorized assistance, and facilitating dishonesty as defined in the Academic Integrity Policy.

Physical Harm: Assault, battery, physical abuse, threats of violence, and any conduct that endangers the health or safety of others.

Harassment and Discrimination: Conduct that harasses, intimidates, or discriminates against any person based on race, color, religion, national origin, sex, sexual orientation, gender identity, age, disability, or veteran status.

Sexual Misconduct: Sexual assault, sexual harassment, sexual exploitation, stalking, dating violence, and domestic violence as defined in the university's Sexual Misconduct Policy.

Property Violations: Theft, vandalism, unauthorized entry, and misuse of university property or the property of others.

Drug and Alcohol Violations: Use, possession, distribution, or being under the influence of illegal drugs or alcohol in violation of university policy or law.

Weapons Violations: Possession or use of firearms, explosives, or other weapons on university premises, except as authorized by law.

Disruptive Conduct: Behavior that disrupts teaching, research, administration, or other university functions, including classroom disruption and obstruction of university activities.

Fraud and Falsification: Knowingly providing false information to the university, forgery, alteration of university documents, and identity fraud.

Computer and Network Violations: Unauthorized access to computer systems, violation of the university's acceptable use policy, and misuse of technology resources.

Sanctions

Sanctions for violations of the Code of Conduct may include:
- Written warning
- Disciplinary probation
- Restitution for damages
- Educational programs or assignments
- Community service
- Loss of privileges
- Residence hall reassignment or removal
- No-contact orders
- Suspension from the university for a specified period
- Expulsion from the university permanently
- Revocation of degree (in cases discovered after graduation)

Appeals

Students may appeal conduct decisions through the Student Conduct Appeals process. Appeals must be submitted in writing within 10 business days of the decision.
"""
    ),
    (
        "career_development_guide.pdf",
        """University Career Development Center Guide

About the Career Development Center

The Career Development Center provides comprehensive career services to students and alumni at all stages of career development. The center is located on the second floor of the Student Services Building and is open Monday through Friday from 8:00 AM to 5:00 PM. Evening hours are available by appointment on Tuesdays and Thursdays until 7:00 PM.

Services Offered

Career Counseling: Professional career counselors help students explore career options, choose majors, and develop career plans. Individual appointments are available. Students may schedule up to six career counseling sessions per academic year.

Resume and Cover Letter Help: The center offers resume and cover letter reviews, templates, and workshops. Students may submit documents for online review through the career portal or schedule an in-person appointment. Reviews are completed within two business days.

Interview Preparation: Mock interviews are available in person and virtually. The center provides feedback on interview skills, answers to common questions, and tips for professional communication. Students should dress professionally for mock interviews.

Career Fairs: The center hosts two major career fairs each year: the Fall Career Fair in October and the Spring Career Fair in March. Over 100 employers attend each fair. Students should bring copies of their resume and dress professionally. A part-time job fair is held in August and January.

Job and Internship Postings: The university's online job portal, Handshake, lists thousands of job and internship opportunities. Students create a profile and can search for positions, apply directly, and track applications. Employers also use Handshake to recruit students for on-campus interviews.

Handshake Access

All currently enrolled students have automatic access to Handshake using their university credentials. Students should complete their profile including their resume, work experience, education, skills, and preferences. Complete profiles receive more employer views.

Internship Programs

The center coordinates the Academic Internship Program, which allows students to earn academic credit for approved internships. Internships must be related to the student's major and approved by both the department and the Career Development Center. Students may earn 1-6 credit hours per internship. A minimum GPA of 2.5 is required to participate.

Graduate School Planning

The center offers resources for students considering graduate or professional school, including guidance on selecting programs, preparing for entrance exams (GRE, GMAT, LSAT, MCAT), writing personal statements, and obtaining letters of recommendation.

Workshops and Events

Workshops are offered throughout the semester on topics including networking, LinkedIn profile optimization, salary negotiation, and professional etiquette. Workshop schedules are posted on the center's website and announced through the student newsletter."""
    ),
    (
        "campus_safety_guide.pdf",
        """University Campus Safety and Security Guide

University Police Department

The University Police Department provides law enforcement and security services to the campus community 24 hours a day, 7 days a week. University police officers are state-certified law enforcement officers with full arrest authority. The department is located at 1500 Campus Drive.

Emergency Contacts

Emergency (police, fire, medical): 911
University Police (non-emergency): 555-0111
Campus Safety Escort Service: 555-0112
Environmental Health and Safety: 555-0113
Counseling Crisis Line: 555-0199

Blue Light Emergency Phones

Blue light emergency phones are located throughout campus at building entrances, parking lots, and major walkways. Press the button to be connected directly to the University Police dispatch. The phones are tested weekly and are operational at all times.

Campus Safety Escort Service

The Campus Safety Escort Service provides free walking escorts to any location on campus 24 hours a day. Students may request an escort by calling 555-0112 or using the campus safety app. Escorts are provided by trained university police aides. Average wait time is 10-15 minutes.

Emergency Notification System

The university uses an emergency notification system to alert the campus community of emergencies, hazards, and closures. All students are automatically enrolled using their university email address and phone number. Students may update their contact information through the Student Portal. Notifications are sent via text message, email, and the university's emergency website.

Severe Weather Procedures

In the event of severe weather, the university will issue alerts through the emergency notification system. Students should proceed to the nearest designated shelter area. Shelter locations are posted in each building near the exit routes. During tornado warnings, students should go to the lowest level of the building, away from windows.

Fire Safety

Fire drills are conducted in all buildings at least twice per academic year. Students must evacuate immediately when the fire alarm sounds. Know at least two exits from each building you frequent. Tampering with fire alarm systems or fire extinguishers is a violation of the Student Code of Conduct and may result in disciplinary action and criminal charges.

Crime Reporting

Students who are victims of or witnesses to a crime should report the incident to the University Police immediately. Anonymous reports may be submitted through the Silent Witness program on the university police website. The university publishes an annual security report containing crime statistics for the previous three years.

Personal Safety Tips

- Keep doors locked at all times
- Do not prop open exterior doors
- Walk in well-lit areas at night
- Use the campus safety escort service when walking alone after dark
- Register valuables with the University Police
- Do not leave belongings unattended in public areas
- Report suspicious activity to the University Police immediately"""   
    ),
    (
        "international_student_services.pdf",
        """University International Student Services Guide

Office of International Student Services

The Office of International Student Services supports international students throughout their academic journey at the University of Technology. The office provides immigration advising, cultural programming, and personal support. The office is located in the International Center at 800 University Drive.

Immigration Advising

International students are required to maintain valid immigration status throughout their enrollment. The office provides advising on F-1 and J-1 visa regulations, including maintaining full-time enrollment, reporting address changes, obtaining travel signatures, and understanding employment authorization.

All international students must maintain full-time enrollment: 12 credit hours for undergraduate students and 9 credit hours for graduate students during fall and spring semesters. Reduced course loads may be authorized for documented medical reasons or academic difficulties in the first semester.

Optional Practical Training

Optional Practical Training allows F-1 students to work off-campus in positions related to their field of study. Students may apply for up to 12 months of OPT per degree level. STEM OPT extensions of an additional 24 months are available for students in STEM-designated programs.

OPT applications are submitted to United States Citizenship and Immigration Services. Students should apply early as processing times can take 3-5 months. Students must have been enrolled full-time for at least one academic year to be eligible.

Curricular Practical Training

Curricular Practical Training is an alternative work authorization for F-1 students that may be used for internships, cooperative education, or practicum experiences that are integral to the student's academic program. CPT may be part-time or full-time and is authorized by the International Student Services office.

Cultural Programs

The office organizes cultural programs throughout the year including International Education Week in November, cultural festivals, conversation partner programs, and excursions to local attractions. These programs help international students connect with each other and with the campus community.

International Student Orientation

All new international students are required to attend International Student Orientation before the start of their first semester. The orientation covers immigration regulations, cultural adjustment, academic expectations, and campus resources. The orientation is held the week before general new student orientation.

Health Insurance

International students are required to maintain health insurance coverage that meets university minimum standards. The university offers a group health insurance plan that international students may purchase. Proof of insurance must be submitted before the start of each semester.

English Language Support

The English Language Institute offers English language courses for international students who need to improve their English proficiency before beginning academic coursework. The institute also offers workshops on academic writing, presentation skills, and American classroom culture throughout the academic year."""
    ),
    (
        "graduate_admissions_guide.pdf",
        """University Graduate Admissions Guide

Graduate Programs Offered

The University of Technology offers master's and doctoral degrees across six colleges. Graduate programs include Master of Business Administration, Master of Science in Computer Science, Master of Education, Master of Science in Engineering, Master of Science in Nursing, Master of Public Health, Doctor of Philosophy in Computer Science, Doctor of Education, and Doctor of Nursing Practice.

Admission Requirements

All graduate applicants must meet the following minimum requirements:
- A bachelor's degree from an accredited institution
- A minimum undergraduate GPA of 3.0 on a 4.0 scale
- Official transcripts from all post-secondary institutions attended
- Three letters of recommendation
- Statement of purpose describing academic and professional goals
- Current resume or curriculum vitae

Additional requirements vary by program and may include:
- Graduate Record Examination (GRE) scores
- Graduate Management Admission Test (GMAT) scores for MBA applicants
- Miller Analogies Test (MAT) scores for Education applicants
- Portfolio or audition for fine arts programs
- Writing sample for humanities programs
- Interview with the graduate program committee

Application Deadlines

Fall semester: Priority deadline February 1, Final deadline April 1
Spring semester: Priority deadline September 1, Final deadline November 1
Summer admission: Varies by program; most programs do not admit for summer

International applicants have earlier deadlines: Fall semester January 15, Spring semester August 1.

Application Fee

The graduate application fee is $75. Fee waivers are available for qualified applicants including McNair Scholars, military veterans, and participants in select outreach programs.

International Applicant Requirements

International applicants must meet additional requirements:
- English proficiency: TOEFL minimum 80 iBT or IELTS minimum 6.5
- Course-by-course credential evaluation from a NACES-approved agency
- Financial documentation demonstrating ability to cover tuition and living expenses
- Copy of passport

Graduate Assistantships

Graduate assistantships provide partial or full tuition waivers plus a stipend in exchange for teaching, research, or administrative service. Assistantships are competitive and awarded by individual programs. Students typically work 20 hours per week. Assistantship applications are submitted directly to the graduate program.

Decision Timeline

Admission decisions are released within 6-8 weeks of the application deadline. Priority applicants receive decisions by April 1 for fall admission. International applicants receive decisions by March 1 for fall admission."""
    ),
    (
        "it_services_guide.pdf",
        """University IT Services Guide

IT Support Center

The IT Support Center provides technology support to all students, faculty, and staff. The center is located on the ground floor of the Library and is open Monday through Thursday from 7:30 AM to 9:00 PM, Friday from 7:30 AM to 6:00 PM, Saturday from 10:00 AM to 6:00 PM, and Sunday from 12:00 PM to 6:00 PM.

Contact Information

Phone: 555-0400
Email: helpdesk@university.edu
Online: it.university.edu
Walk-in: Library, Ground Floor

Campus WiFi

The university provides wireless internet access throughout campus including all academic buildings, residence halls, libraries, dining facilities, and outdoor spaces. Three wireless networks are available:

Eduroam: Secure network for students, faculty, and staff. Use your university email address and password. This is the recommended network.

University-Guest: Open network for visitors. Requires daily registration through the guest portal.

University-IoT: Network for internet-connected devices such as gaming consoles, smart TVs, and streaming devices. Requires device registration through the IT portal.

Computer Labs

Open computer labs are located in the Library (first and second floors), Student Services Building (room 150), and in each academic building. Labs are equipped with Windows and Mac computers, printers, scanners, and productivity software including Microsoft Office 365, Adobe Creative Cloud, and statistical analysis software.

Printing Services

Students receive a printing credit of $20 per semester. Black and white printing is $0.05 per page. Color printing is $0.25 per page. Printing credits may be added through the Student Portal. Print release stations are located in all computer labs and the Library.

Software Access

Students have free access to Microsoft Office 365 including Word, Excel, PowerPoint, Teams, and OneDrive with 1 TB of cloud storage. Adobe Creative Cloud is available in campus computer labs. Statistical software including SPSS, Stata, and R is available in designated labs and through the virtual desktop.

Virtual Desktop

The university provides virtual desktop infrastructure that allows students to access campus software from their personal devices. The virtual desktop is accessible through a web browser and requires no special software installation.

Student Email

All students receive a university email address. Official university communications are sent to this address. Students are responsible for checking their university email regularly. Email forwarding is available but not recommended as some messages may be blocked by external providers.

Password Management

Students set their initial password during the admissions process. Passwords must be changed every 180 days. Password resets may be done through the IT portal or in person at the IT Support Center with a valid photo ID."""
    ),
    (
        "refund_policy.pdf",
        """University Tuition Refund Policy

Purpose

This policy governs refunds of tuition and fees when students withdraw from courses or from the university. Refund amounts are based on the timing of the withdrawal.

Course Withdrawal Refunds

Students who withdraw from individual courses may receive a tuition refund according to the following schedule:

Before the first day of classes: 100% refund
During the first week of classes (add-drop period): 100% refund
During the second week of classes: 75% refund
During the third week of classes: 50% refund
During the fourth week of classes: 25% refund
After the fourth week of classes: No refund

Course-specific fees such as lab fees and studio fees are refunded at the same percentage as tuition.

Complete Withdrawal from the University

Students who withdraw completely from the university are subject to the federal Return of Title IV Funds policy. The refund calculation is based on the percentage of the semester completed. Students who complete 60% or more of the semester are considered to have earned all financial aid and are not eligible for a refund of tuition.

Refund Calculation Example: If a student withdraws after completing 20% of the semester, the university retains 20% of tuition and fees and refunds 80%.

Housing and Meal Plan Refunds

Housing refunds are prorated based on the date of check-out from the residence hall. A $300 administrative fee is deducted from housing refunds. Meal plan refunds are prorated based on the number of weeks remaining in the semester. A $100 administrative fee is deducted from meal plan refunds.

No housing or meal plan refunds are given after the tenth week of the semester.

Refund Processing

Refunds are processed within 14 business days of the official withdrawal or drop date. Refunds are issued through direct deposit if the student has set up direct deposit, or by check mailed to the student's current address on file. Students should verify their address in the Student Portal.

Students who received financial aid may have refunds returned to the aid program before any funds are disbursed to the student.

Non-Refundable Fees

The following fees are non-refundable: application fee, late payment fee, transcript fee, graduation fee, and payment plan enrollment fee."""
    ),
    (
        "work_study_program.pdf",
        """University Federal Work-Study Program Guide

About the Work-Study Program

The Federal Work-Study Program provides part-time employment opportunities for undergraduate and graduate students with financial need. Work-study allows students to earn money to help pay for educational expenses while gaining valuable work experience.

Eligibility

To be eligible for the work-study program, students must:
- Complete the Free Application for Federal Student Aid (FAFSA)
- Demonstrate financial need as determined by the FAFSA
- Be enrolled at least half-time (6+ credit hours for undergraduates, 5+ for graduates)
- Be a U.S. citizen, permanent resident, or eligible non-citizen
- Maintain satisfactory academic progress

Award Amounts

Work-study awards vary based on financial need and available funding. Typical awards range from $2,000 to $5,000 per academic year. Students may earn up to their award amount. Earnings are paid directly to the student through bi-weekly payroll and are not applied to tuition.

Finding a Work-Study Position

Work-study positions are posted on the Handshake job portal. Students with work-study awards can browse available positions and apply directly. Positions are available in various departments across campus including libraries, academic departments, administrative offices, and community service organizations.

Types of Positions

On-Campus Positions: Library assistants, office assistants, lab assistants, tutors, research assistants, IT support assistants, and recreation center attendants.

Community Service Positions: Tutoring and mentoring in local schools, working with nonprofit organizations, and assisting with community outreach programs.

America Reads and America Counts: Federal programs that place work-study students in local schools to provide tutoring in reading and mathematics.

Earnings and Hours

Work-study students may work up to 20 hours per week during fall and spring semesters and up to 40 hours per week during summer and breaks. Students are paid at least the federal minimum wage. Pay rates vary based on the position and may be higher for positions requiring specialized skills.

Students may not work more than 8 hours in a single day.

Renewal

Work-study eligibility must be renewed each year by completing the FAFSA by the March 1 priority deadline. Award amounts may change based on changes in financial need and available funding.

Federal work-study earnings do not count against students when applying for federal financial aid in future years.

Termination

Work-study employment may be terminated if the student's enrollment drops below half-time, the student's work-study award is exhausted, or the student fails to maintain satisfactory academic progress. Students who withdraw from the university must stop working immediately."""
    ),
]

# ============================================================================
# GENERATE EXTENDED CHUNK MAPPING
# ============================================================================

with open(CHUNK_MAPPING_PATH, 'r') as f:
    existing_chunks = json.load(f)

existing_doc_names = {c['document_name'] for c in existing_chunks}
next_id = max(int(c['chunk_id']) for c in existing_chunks) + 1

new_chunks = []
for doc_name, text in NEW_DOCUMENTS:
    new_chunks.append({
        'chunk_id': str(next_id),
        'document_name': doc_name,
        'text': text
    })
    next_id += 1

extended_mapping = existing_chunks + new_chunks

with open(EXTENDED_MAPPING_PATH, 'w') as f:
    json.dump(extended_mapping, f, indent=2)

logger.info(f"Extended chunk mapping written to {EXTENDED_MAPPING_PATH}")
logger.info(f"Existing chunks: {len(existing_chunks)}")
logger.info(f"New chunks: {len(new_chunks)}")
logger.info(f"Total chunks: {len(extended_mapping)}")

# ============================================================================
# PRINT SUMMARY
# ============================================================================

print("\n=== CORPUS EXPANSION SUMMARY ===")
print(f"Document count: {len(existing_doc_names)} -> {len(existing_doc_names) + len(NEW_DOCUMENTS)}")
print(f"Chunk count: {len(existing_chunks)} -> {len(extended_mapping)}")

added_categories = {
    "P0 (V2 Expected)": 11,
    "P1 (New Categories)": 9,
}
print(f"\nP0 documents (V2 expected): {added_categories['P0 (V2 Expected)']}")
print(f"P1 documents (new categories): {added_categories['P1 (New Categories)']}")

p0_docs = [d[0] for d in NEW_DOCUMENTS[:11]]
p1_docs = [d[0] for d in NEW_DOCUMENTS[11:]]
print(f"\nP0 documents:")
for d in p0_docs:
    print(f"  - {d}")
print(f"\nP1 documents:")
for d in p1_docs:
    print(f"  - {d}")

print("\nCategories covered after expansion:")
categories = {
    "Admissions": ["undergraduate_catalog_2023-2024.pdf", "cs_department_handbook.pdf", "graduate_admissions_guide.pdf"],
    "Attendance": ["attendance_policy.pdf", "academic_regulations.pdf"],
    "Scholarships": ["scholarship_guide.pdf", "work_study_program.pdf", "financial_aid_guide.pdf"],
    "Fees": ["tuition_and_fees.pdf", "billing_calendar.pdf", "refund_policy.pdf"],
    "Hostel": ["housing_guide.pdf", "residential_life_handbook.pdf"],
    "Examinations": ["exam_conflict_resolution.pdf", "exam_scheduling_policy.pdf"],
    "Academic Calendar": ["academic_calendar.pdf"],
    "Academic Policies": ["academic_regulations.pdf", "academic_standing_policy.pdf", "academic_reinstatement.pdf", "course_withdrawal_policy.pdf", "late_assignment_policy.pdf", "major_declaration_policy.pdf", "transfer_credit_policy.pdf", "academic_integrity_policy.pdf", "declaration_of_minor_form.pdf", "degree_requirements.pdf", "grade_appeal_policy.pdf", "student_code_of_conduct.pdf"],
    "Student Services": ["financial_aid_guide.pdf", "housing_guide.pdf", "library_services.pdf", "student_handbook.pdf", "tutoring_services.pdf", "mental_health_resources.pdf", "immunization_policy.pdf", "registration_guidelines.pdf", "academic_services_guide.pdf", "disability_services_guide.pdf", "registrar_office_guide.pdf", "career_development_guide.pdf", "campus_safety_guide.pdf", "international_student_services.pdf", "it_services_guide.pdf", "scholarship_guide.pdf", "work_study_program.pdf"],
}
for cat, docs in sorted(categories.items()):
    print(f"  {cat}: {len(docs)} documents")

print("\n=== KEEP EXISTING chunk_mapping.json FOR BACKWARD COMPAT ===")
print("Extended mapping is at: chunk_mapping_extended.json")

if __name__ == '__main__':
    pass
