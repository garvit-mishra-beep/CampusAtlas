# CampusAtlas

## Product Requirements Document (PRD)

**Product:** Institutional Knowledge Platform
**Release:** Administrative Intelligence (V1)
**Version:** 4.0
**Status:** Draft

CampusAtlas is the product. Administrative Intelligence is this release's capability — later releases add Academic Intelligence, Student Success, Faculty Intelligence, and Institutional Intelligence without the product itself being renamed.

---

# Vision

CampusAtlas aims to become the trusted AI interface for institutional knowledge.

Its mission is to transform official university documentation into an intelligent, conversational experience that enables students, faculty, and administrators to access accurate information through natural language — while preserving transparency, governance, and trust.

---

# 1. Product Definition

> **This release — Administrative Intelligence — is an AI-powered institutional operations capability that retrieves and cites answers to administrative and regulatory questions exclusively from university-approved documents.**

This release does not attempt to explain academic concepts, tutor students, or handle course material. It answers one class of question well: *"What does the university's official documentation say about X?"*

---

# 2. Problem Statement

Students and faculty routinely need answers to questions like *"what's the attendance requirement,"* *"when is the exam form due,"* or *"can I apply for revaluation."* These answers already exist in official regulations, policies, and circulars — but finding them means searching scattered PDFs, notice boards, or asking faculty who answer the same question repeatedly every semester.

A general-purpose AI assistant can't be trusted here: it can't tell an official regulation from a forum post, doesn't know if a policy has been updated, and can't say where an answer came from. For administrative questions, a wrong or outdated answer has real consequences — a missed deadline, an incorrectly assumed exemption — so the bar for this release is closer to "verified lookup" than "helpful chatbot."

---

# 3. Scope

## 3.1 In Scope (Administrative Intelligence)

* Academic regulations
* Examination rules and procedures
* Attendance policy
* Fee structures and deadlines
* Circulars and notices
* Semester registration procedures
* Departmental *administrative* notices (not curriculum)

## 3.2 Explicitly Out of Scope for This Release

* **Academic Intelligence** (concept explanation, lecture notes, course material) — deferred to a later release. Nothing in this PRD should be read as authorizing academic-concept Q&A; that requires its own scope, boundary rules, and explain-vs-retrieve policy, to be specified when that phase begins.
* Student Support knowledge (hostel, transport, scholarships) — future scope.
* Departmental curriculum content — belongs to Academic Intelligence, not this release.
* Any cross-capability query routing — moot until Academic Intelligence exists. **This is a deferred decision, not a resolved one** — flag it explicitly when Academic Intelligence scoping begins, so it isn't silently assumed away.
* Internet search, general chatbot functionality, multi-turn academic tutoring.

---

# 4. Product Principles

1. **Retrieval before generation** — every answer must originate from a retrieved, active institutional document.
2. **Near-verbatim over paraphrase** — this release reports policy close to its source wording. This is a deliberate departure from a more conversational "explain it" style: a confidently reworded attendance rule that drifts from the source is worse than a stiff but accurate quote.
3. **Trust over intelligence** — if evidence doesn't exist or is ambiguous, the system says so. It does not infer, estimate, or fill gaps.
4. **Refuse rather than approximate** — the failure posture is conservative to the point of declining to answer, because being wrong here has consequences (missed deadlines, wrong assumptions about eligibility) that a hedge doesn't fix.

---

# 5. Product Constraints

CampusAtlas Administrative Intelligence **shall not**:

* Answer from pretrained model memory.
* Modify institutional wording.
* Invent university policies.
* Merge conflicting regulations.
* Ignore governance metadata.
* Retrieve superseded documents.
* Answer using internet sources.

---

# 6. Personas

**Student** — Wants fast, trustworthy answers to administrative questions (attendance, fees, exam rules) without digging through scattered PDFs or waiting on a faculty reply. Trusts an answer specifically because it's cited back to an official document.

**Faculty** — Wants repetitive administrative questions handled without their involvement, and wants to trust that when a student cites CampusAtlas, the citation is accurate and current.

**Administrator** — Owns the knowledge base: uploading, retiring, and replacing documents. Cares most about governance — that outdated material never surfaces as current guidance, and that every change is auditable.

---

# 7. Knowledge Model

* Regulations
* Policies
* Circulars
* Notices
* Fee schedules
* Departmental administrative notices

---

# 8. Knowledge Source Hierarchy

| Priority | Source | Status |
|---|---|---|
| 1 | Official University Regulations | Active |
| 2 | Official Policies | Active |
| 3 | Departmental Administrative Notices | Active |
| 4 | Circulars | Active |
| 5 | External sources | Disabled |

If two same-priority sources conflict (e.g. two circulars disagree), the system does not silently pick one — it surfaces both citations and states that a conflict exists, rather than resolving it algorithmically.

---

# 9. Conceptual Flow

```
User Question
      │
      ▼
Intent Understanding
      │
      ▼
Hybrid Retrieval
      │
      ▼
Governance Filter
      │
      ▼
Reranking
      │
      ▼
Grounded Generation
      │
      ▼
Citation-backed Response
```

Governance filtering sits *before* reranking, not after — a superseded document should never reach the candidate pool a human or model sees, let alone the final answer (see §10.2, §11).

---

# 10. Retrieval Quality (Primary Engineering Focus)

Retrieval quality is the primary determinant of answer quality. Improvements to retrieval shall be prioritized over changes to language models unless evaluation demonstrates otherwise.

Everything else in this PRD — citations, trust, refusal behavior — is only as good as what gets retrieved. Generation is comparatively low-risk once retrieval is solid, because this release reports near-verbatim (§4.2) rather than reasoning heavily over the retrieved text.

## 10.1 Chunking Strategy

Regulatory and policy documents are structured (numbered sections, clauses, sub-clauses), and fixed-size token chunking will routinely split a clause mid-sentence or separate a rule from its exception. Chunking shall be **structure-aware**, not fixed-window:

* Split along the document's own structural boundaries (sections, clauses, numbered items) rather than arbitrary token counts.
* Each chunk shall retain enough context to be independently correct if quoted alone — e.g. a clause chunk should carry its section heading and clause number, not just the sentence.
* A clause that references another clause (e.g. "as defined in Section 4.1") should not be split away from enough context to make the reference meaningless — retrieval should be able to pull the referenced clause too, not just the one mentioning it.

## 10.2 Retrieval Method

Pure dense (embedding) retrieval alone is not sufficient for this domain — exact terms (section numbers, specific policy names, numeric thresholds like "75% attendance") matter, and dense retrieval alone tends to blur these. Retrieval shall be **hybrid**:

* Dense vector search (semantic similarity) combined with keyword/sparse search (exact term and number matching).
* Results merged and **reranked** before being passed to generation — a reranking pass over the top-N hybrid candidates is what closes the gap between "something relevant came back" and "the exact clause that answers the question came back."
* Retrieval shall respect document governance at the retrieval layer, not after — superseded/retired/draft documents shall be excluded from the candidate set before ranking, not filtered out afterward as a patch.

## 10.3 Evaluation Harness

Recall@10 (§14) is a target, not a plan. It's only meaningful against a concrete, maintained test set:

* Maintain a fixed set of real administrative questions, each paired with the specific document(s)/clause(s) that should be retrieved as the correct source.
* This set should be re-run on every material change to chunking, embedding, or ranking — retrieval quality shall be regression-tested the same way code is.
* The test set should include adversarial cases on purpose: near-duplicate clauses across two circulars, superseded-vs-active versions of the same policy, and questions phrased differently from the source document's wording (paraphrase robustness).

## 10.4 Failure Attribution

When an answer is wrong, the system shall make it possible to determine **where** it went wrong:

* **Retrieval failure** — the wrong chunk (or no chunk) was retrieved. Fix: chunking, hybrid weighting, or reranking.
* **Grounding failure** — the right chunk was retrieved, but the generated response drifted from it (paraphrase error, dropped condition, wrong number). Fix: the generation/grounding prompt, not retrieval.

Without separating these two failure modes in evaluation, engineering effort risks being spent on the wrong half of the pipeline. Each entry in the evaluation harness (§10.3) should be tagged with which stage failed when a run doesn't pass.

---

# 11. Functional Requirements

## Authentication
Secure authentication with role-based access control; administrative functions restricted to authorized users.

## Knowledge Base Management
Administrators can upload, delete, replace, and organize documents (PDF, DOCX, PPTX), and view processing status.

## Document Governance
Every document maintains: unique identity, version number, effective date, publication date, lifecycle status, and audit history.

Lifecycle states: **Draft → Active → Superseded → Retired.** Draft is never retrievable in user-facing answers. Only Active documents are authoritative. Replacing a document preserves the prior version for audit but removes it from the active retrieval set immediately.

## Conversational Q&A
Users ask questions naturally and can follow up; responses stay grounded in retrieved evidence.

## Citations
Every supported answer includes source document, citation, and page reference where available.

## Unknown / Unsupported Questions
If evidence is unavailable, the system responds:

> **"Information not found in the university database."**

No answer is generated without supporting evidence.

---

# 12. Non-Functional Requirements

| Requirement | Target |
|---|---|
| Availability | 99.5% |
| Latency | Median < 3s |
| Security | Role-based access control |
| Auditability | Every administrative action logged |
| Scalability | Support multiple universities |
| Maintainability | Retrieval components (chunking, embedding, reranking) replaceable independently |

---

# 13. Error Philosophy

| Failure | Behavior |
|---|---|
| Upload fails | Admin sees explicit failure reason; document not marked Active |
| Parser/OCR fails | Document flagged unprocessed, excluded from retrieval, admin notified |
| Retrieval returns nothing | User gets "Information not found in the university database" |
| Model timeout | User told to retry; no partial unlabeled answer shown |
| Citation missing for a claim | Claim is treated as unsupported, not shown as answered |

---

# 14. Success Metrics

| Metric | Target |
|---|---|
| Citation coverage | 100% of supported answers |
| Unsupported hallucinations | 0 |
| Retrieval Recall@10 | > 90% |
| Median response time | < 3s |
| Document processing success | > 99% |

---

# 15. Product Success Definition

CampusAtlas is successful when users trust it as the primary source for institutional administrative knowledge, reducing reliance on manual document searches and repetitive administrative support.

---

# 16. Future Phases (Direction, Not Commitment)

This PRD covers Administrative Intelligence only. Later phases are named here so scope decisions made in this release (e.g. document-only governance, no personal student data) aren't accidentally reopened by a future team without a deliberate scoping pass.

| Phase | Capability | Notes |
|---|---|---|
| Academic Intelligence | Concept explanation from course material | Separate RAG system, separate explain-vs-retrieve policy |
| Student Success | Personalized recommendations from grades/attendance/deadlines | **Not RAG** — requires its own data model, ERP integration, and privacy/consent governance distinct from this release's document governance |
| Faculty Intelligence | Analytics and tools for teaching staff | — |
| Institutional Intelligence | Management-level analytics across departments and policies | — |

Each phase requires its own PRD and its own scoping conversation before implementation begins. Nothing above is authorized by this document.

---

# 17. Acceptance Criteria

* Administrators can upload and manage documents under full governance.
* Users can ask administrative/regulatory questions and get grounded, cited answers.
* No answer is ever generated from model memory alone.
* Superseded, retired, and draft documents are never presented as current.
* Same-priority source conflicts are surfaced, not silently resolved.
* Unsupported questions return the exact defined "not found" response.
* Academic Intelligence, Student Success, and cross-capability routing remain explicitly out of scope — not partially implemented, not silently assumed.

---

# Changelog

**v4.0** — Renamed release from "Admin Brain" to "Administrative Intelligence"; retitled the document as CampusAtlas (product) / Administrative Intelligence (release) so future capabilities don't require renaming the product. Added Vision (pre-§1), Product Constraints (§5), lightweight Personas (§6), a Conceptual Flow diagram (§9), Non-Functional Requirements (§12), and a one-sentence Product Success Definition (§15). Added the retrieval-priority principle explicitly to §10: retrieval improvements are prioritized over model changes unless evaluation proves otherwise.

**v3.0** — Rebuilt from scratch as a lean, single-capability V1. Academic Intelligence formally split out and deferred; cross-capability routing marked as an open decision to revisit later, rather than resolved by omission. Retrieval Quality section added as the primary engineering focus — structure-aware chunking, hybrid retrieval + reranking, a maintained evaluation harness, and retrieval-vs-grounding failure attribution.
