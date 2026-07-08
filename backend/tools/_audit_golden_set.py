"""Phase 1: Golden Set Audit — inspect every question-chunk pair."""
import json

RELEVANT_SECTIONS = {
    "What are the admission requirements for the Computer Science undergraduate program?": {
        "expected_sections": ["Admission Requirements", "Computer Science Admissions"],
        "expected_docs": ["undergraduate_catalog_2023-2024.pdf", "cs_department_handbook.pdf"],
    },
    "What is the minimum attendance requirement for undergraduate courses?": {
        "expected_sections": ["Attendance Requirements", "Class Attendance Policy"],
        "expected_docs": ["attendance_policy.pdf", "academic_regulations.pdf"],
    },
    "What is the deadline for dropping a course without academic penalty?": {
        "expected_sections": ["Important Dates", "Course Withdrawal Deadlines"],
        "expected_docs": ["academic_calendar.pdf", "registration_guidelines.pdf"],
    },
    "What are the requirements for satisfactory academic progress?": {
        "expected_sections": ["Satisfactory Academic Progress", "Academic Standards"],
        "expected_docs": ["academic_standing_policy.pdf", "student_handbook.pdf"],
    },
    "What is the tuition payment deadline for the fall semester?": {
        "expected_sections": ["Payment Deadlines", "Fall Semester Charges"],
        "expected_docs": ["tuition_and_fees.pdf", "billing_calendar.pdf"],
    },
    "How do I apply for on-campus housing?": {
        "expected_sections": ["Application Process", "Housing Application"],
        "expected_docs": ["housing_guide.pdf", "residential_life_handbook.pdf"],
    },
    "What are the library hours during finals week?": {
        "expected_sections": ["Hours of Operation", "Finals Week Schedule"],
        "expected_docs": ["library_hours.pdf", "academic_services_guide.pdf"],
    },
    "What is the process for requesting disability accommodations?": {
        "expected_sections": ["Disability Services", "Accommodation Process"],
        "expected_docs": ["disability_services_guide.pdf", "student_handbook.pdf"],
    },
    "How many credits are required to graduate with a bachelor's degree?": {
        "expected_sections": ["Graduation Requirements", "Credit Requirements"],
        "expected_docs": ["degree_requirements.pdf", "academic_catalog.pdf"],
    },
    "What is the policy on late assignment submissions?": {
        "expected_sections": ["Late Work Policy", "Assignment Deadlines"],
        "expected_docs": ["academic_integrity_policy.pdf", "course_syllabus_guidelines.pdf"],
    },
    "What are the requirements for declaring a minor?": {
        "expected_sections": ["Minor Declaration", "Minors"],
        "expected_docs": ["declaration_of_minor_form.pdf", "academic_programs_catalog.pdf"],
    },
    "What is the policy on final exam scheduling conflicts?": {
        "expected_sections": ["Final Examination Schedule", "Exam Conflict Resolution"],
        "expected_docs": ["exam_scheduling_policy.pdf", "registrar_office_guide.pdf"],
    },
    "What is the policy on academic probation?": {
        "expected_sections": ["Academic Probation", "Academic Standing"],
        "expected_docs": ["academic_standing_policy.pdf", "student_handbook.pdf"],
    },
}

def contains_any(text, keywords):
    text_lower = text.lower()
    for kw in keywords:
        if kw.lower() in text_lower:
            return True
    return False

def audit():
    golden = json.load(open("evaluation/corpus/REAL_GOLDEN_SET.json"))
    chunks = json.load(open("evaluation/corpus/chunk_mapping.json"))
    original = json.load(open("evaluation/datasets/golden_set.json"))
    
    chunk_lookup = {c["chunk_id"]: c for c in chunks}
    
    lines = []
    lines.append("# Golden Set Audit")
    lines.append("")
    lines.append("Audit of every question-chunk pair in REAL_GOLDEN_SET.json.")
    lines.append("")
    lines.append(f"Total questions: {len(golden)}")
    lines.append(f"Total expected chunks: {sum(len(q['expected_chunk_ids']) for q in golden)}")
    lines.append("")
    
    total_valid = 0
    total_partial = 0
    total_invalid = 0
    question_summaries = []
    
    for qi, qitem in enumerate(golden):
        question = qitem["question"]
        expected_ids = qitem["expected_chunk_ids"]
        og = original[qi]
        expected_docs = og.get("expected_documents", [])
        expected_sections = RELEVANT_SECTIONS[question]["expected_sections"]
        keywords = og.get("expected_answer_contains", [])
        
        lines.append(f"## Q{qi}: {question}")
        lines.append(f"")
        lines.append(f"**Expected documents:** {expected_docs}")
        lines.append(f"**Expected sections:** {expected_sections}")
        lines.append(f"**Keywords:** {keywords}")
        lines.append(f"")
        lines.append(f"| Chunk ID | Document | Valid? | Reason |")
        lines.append(f"|----------|----------|--------|--------|")
        
        valid_count = 0
        partial_count = 0
        invalid_count = 0
        
        for cid in expected_ids:
            chunk = chunk_lookup.get(cid)
            if not chunk:
                lines.append(f"| {cid} | *missing* | INVALID | Chunk not found in mapping |")
                invalid_count += 1
                continue
            
            doc = chunk["document_name"]
            text_preview = chunk["text"][:150].replace("\n", " ")
            
            # Check validity
            in_expected_doc = doc in expected_docs
            contains_keyword = contains_any(chunk["text"], keywords)
            doc_name_relevant = any(kw.lower() in doc.lower().replace(".pdf","").replace("_"," ") for kw in question.lower().split() if len(kw) > 3)
            
            # Determine validity
            if in_expected_doc and contains_keyword:
                valid_count += 1
                status = "VALID"
                reason = f"From expected document '{doc}' AND contains keywords"
            elif in_expected_doc and not contains_keyword:
                partial_count += 1
                status = "PARTIALLY_VALID"
                reason = f"From expected document '{doc}' but content doesn't contain question keywords (neighbor chunk)"
            elif not in_expected_doc and contains_keyword:
                # Check if document is thematically related
                doc_lower = doc.lower().replace(".pdf","").replace("_"," ")
                q_lower = question.lower()
                thematic = any(w in doc_lower for w in ["academic", "policy", "student", "general", "regulation"])
                if thematic and any(kw.lower() in doc_lower for kw in question.lower().split() if len(kw) > 4):
                    partial_count += 1
                    status = "PARTIALLY_VALID"
                    reason = f"Keyword match on thematic doc '{doc}' (not in expected_docs but related)"
                else:
                    invalid_count += 1
                    status = "INVALID"
                    reason = f"Keyword match on WRONG document '{doc}' (not in expected_docs)"
            else:
                invalid_count += 1
                status = "INVALID"
                reason = f"Neither expected doc nor keyword match"
            
            lines.append(f"| {cid} | {doc} | {status} | {reason} |")
        
        q_valid = f"{valid_count}/{len(expected_ids)}"
        lines.append(f"")
        lines.append(f"**Summary:** {valid_count} VALID, {invalid_count} INVALID out of {len(expected_ids)}")
        lines.append(f"")
        
        total_valid += valid_count
        total_invalid += invalid_count
        
        question_summaries.append((qi, question[:50], valid_count, invalid_count, len(expected_ids)))
    
    # Summary table
    lines.append(f"")
    lines.append(f"## Overall Summary")
    lines.append(f"")
    lines.append(f"| Question | Valid | Invalid | Total | Valid % |")
    lines.append(f"|----------|-------|---------|-------|---------|")
    for qi, qname, v, iv, t in question_summaries:
        pct = round(100 * v / t) if t else 0
        lines.append(f"| Q{qi}: {qname} | {v} | {iv} | {t} | {pct}% |")
    
    contamination = round(100 * total_invalid / (total_valid + total_invalid))
    lines.append(f"")
    lines.append(f"**Overall:** {total_valid} VALID, {total_invalid} INVALID (contamination rate: {contamination}%)")
    
    # Additional: missing documents
    lines.append(f"")
    lines.append(f"## Missing Documents")
    lines.append(f"")
    all_expected_docs = set()
    existing_docs = set(c["document_name"] for c in chunks)
    for og in original:
        for d in og.get("expected_documents", []):
            all_expected_docs.add(d)
    missing = sorted(all_expected_docs - existing_docs)
    lines.append(f"The following {len(missing)} documents are listed in `expected_documents` but are NOT in the corpus:")
    for d in missing:
        lines.append(f"- `{d}`")
    
    report = "\n".join(lines)
    with open("evaluation/reports/GOLDEN_SET_AUDIT.md", "w") as f:
        f.write(report)
    print("Written GOLDEN_SET_AUDIT.md")
    print(f"Summary: {total_valid} VALID, {total_invalid} INVALID ({contamination}% contamination)")

if __name__ == "__main__":
    audit()
