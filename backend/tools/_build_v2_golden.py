"""Build REAL_GOLDEN_SET_V2.json with manually curated relevance judgments."""
import json

chunks = json.load(open("evaluation/corpus/chunk_mapping.json"))
original = json.load(open("evaluation/datasets/golden_set.json"))

chunks_by_doc = {}
for c in chunks:
    chunks_by_doc.setdefault(c["document_name"], []).append(c)

def doc_has_text(doc_name, text):
    """Check if any chunk in a document contains the given text."""
    for c in chunks_by_doc.get(doc_name, []):
        if text.lower() in c["text"].lower():
            return True
    return False

def all_chunk_ids(doc_names):
    """Get all chunk IDs from given document names that exist in corpus."""
    ids = []
    for d in doc_names:
        for c in chunks_by_doc.get(d, []):
            ids.append(c["chunk_id"])
    return sorted(set(ids))

# Manual curation: for each question, specify:
# - primary: the single best chunk
# - relevant: all chunks that answer the question (from any relevant doc)
# - documents: documents considered relevant
MANUAL = [
    { # Q0: CS admission requirements
        "question": "What are the admission requirements for the Computer Science undergraduate program?",
        "documents": ["undergraduate_catalog_2023-2024.pdf", "cs_department_handbook.pdf"],
        "primary": "22",
        "relevant": ["7", "22"],
        "category": "Admissions",
    },
    { # Q1: minimum attendance requirement
        "question": "What is the minimum attendance requirement for undergraduate courses?",
        "documents": ["attendance_policy.pdf", "academic_regulations.pdf"],
        "primary": "4",
        "relevant": ["1", "4"],
        "category": "Attendance",
    },
    { # Q2: dropping course deadline
        "question": "What is the deadline for dropping a course without academic penalty?",
        "documents": ["academic_calendar.pdf", "registration_guidelines.pdf", "course_withdrawal_policy.pdf", "academic_regulations.pdf"],
        "primary": "0",
        "relevant": ["0", "1", "6", "16"],
        "category": "Academic Policies",
    },
    { # Q3: satisfactory academic progress
        "question": "What are the requirements for satisfactory academic progress?",
        "documents": ["academic_standing_policy.pdf", "student_handbook.pdf"],
        "primary": "3",
        "relevant": ["3", "18"],
        "category": "Academic Policies",
    },
    { # Q4: tuition payment deadline
        "question": "What is the tuition payment deadline for the fall semester?",
        "documents": ["tuition_and_fees.pdf", "billing_calendar.pdf"],
        "primary": "20",
        "relevant": ["5", "20"],
        "category": "Fee Policies",
    },
    { # Q5: on-campus housing application
        "question": "How do I apply for on-campus housing?",
        "documents": ["housing_guide.pdf", "residential_life_handbook.pdf"],
        "primary": "10",
        "relevant": ["10", "17"],
        "category": "Campus Services",
    },
    { # Q6: library hours during finals
        "question": "What are the library hours during finals week?",
        # Expected docs not in corpus. Best available: library_services.pdf
        "documents": ["library_services.pdf", "student_handbook.pdf"],
        "primary": "13",
        "relevant": ["13", "18"],
        "category": "Campus Services",
        "note": "Expected docs library_hours.pdf and academic_services_guide.pdf not in corpus. Using library_services.pdf (the only library doc) and student_handbook.pdf (mentions library hours)"
    },
    { # Q7: disability accommodations
        "question": "What is the process for requesting disability accommodations?",
        "documents": ["student_handbook.pdf"],
        "primary": "18",
        "relevant": ["18"],
        "category": "Campus Services",
        "note": "Expected doc disability_services_guide.pdf not in corpus. student_handbook.pdf mentions but lacks full details — partial coverage."
    },
    { # Q8: credits to graduate
        "question": "How many credits are required to graduate with a bachelor's degree?",
        "documents": ["undergraduate_catalog_2023-2024.pdf"],
        "primary": "23",
        "relevant": ["23"],
        "category": "Academic Policies",
        "note": "Expected docs degree_requirements.pdf and academic_catalog.pdf not in corpus. undergraduate_catalog_2023-2024.pdf has 'Graduation Requirements' section."
    },
    { # Q9: late assignment policy
        "question": "What is the policy on late assignment submissions?",
        "documents": ["late_assignment_policy.pdf"],
        "primary": "12",
        "relevant": ["12"],
        "category": "Academic Policies",
        "note": "Expected docs academic_integrity_policy.pdf and course_syllabus_guidelines.pdf not in corpus. late_assignment_policy.pdf covers the topic."
    },
    { # Q10: declaring a minor
        "question": "What are the requirements for declaring a minor?",
        "documents": ["major_declaration_policy.pdf"],
        "primary": "14",
        "relevant": ["14"],
        "category": "Academic Policies",
        "note": "Expected docs declaration_of_minor_form.pdf and academic_programs_catalog.pdf not in corpus. major_declaration_policy.pdf covers declaring/changing majors (most relevant available)."
    },
    { # Q11: exam scheduling conflicts
        "question": "What is the policy on final exam scheduling conflicts?",
        "documents": ["exam_conflict_resolution.pdf"],
        "primary": "8",
        "relevant": ["8"],
        "category": "Examinations",
        "note": "Expected docs exam_scheduling_policy.pdf and registrar_office_guide.pdf not in corpus. exam_conflict_resolution.pdf covers the topic."
    },
    { # Q12: academic probation
        "question": "What is the policy on academic probation?",
        "documents": ["academic_standing_policy.pdf", "student_handbook.pdf"],
        "primary": "3",
        "relevant": ["3", "18"],
        "category": "Academic Policies",
    },
]

golden_v2 = []
for item in MANUAL:
    # Get all chunk IDs from specified documents
    doc_chunk_ids = sorted(set(
        cid for d in item["documents"]
        for c in chunks_by_doc.get(d, [])
        for cid in [c["chunk_id"]]
    ))
    
    entry = {
        "question": item["question"],
        "relevant_documents": item["documents"],
        "relevant_chunks": item["relevant"],
        "expected_documents": item["documents"],
        "expected_chunk_ids": item["relevant"],
        "all_document_chunks": doc_chunk_ids,
        "primary_chunk": item["primary"],
        "secondary_chunks": sorted(set(item["relevant"]) - {item["primary"]}),
        "category": item.get("category", "Unknown"),
        "tier_level": original[[o["question"] for o in original].index(item["question"])]["tier_level"],
        "department": original[[o["question"] for o in original].index(item["question"])]["department"],
    }
    if "note" in item:
        entry["notes"] = item["note"]
    golden_v2.append(entry)
    
    print("Q%d: %s" % (len(golden_v2)-1, item["question"][:40]))
    print("  Docs: %s" % item["documents"])
    print("  Relevant chunks: %s" % item["relevant"])
    print("  All chunks from docs: %s" % doc_chunk_ids)

with open("evaluation/corpus/REAL_GOLDEN_SET_V2.json", "w") as f:
    json.dump(golden_v2, f, indent=2)
print("\nWritten REAL_GOLDEN_SET_V2.json")
