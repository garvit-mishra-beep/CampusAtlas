# Product Requirements Document (PRD)

## 1. Problem Statement
University students face fragmented access to learning materials, university regulations, and syllabus outlines. Existing generic LLM tools are highly prone to hallucinating facts, which leads to academic errors and administrative violations.

## 2. Product Vision
SLM (Student Learning Machine) is a retrieval-first academic knowledge platform that acts as a secure, institutional information layer.

## 3. Product Persona
- **Undergraduate Students**: Seeking course notes Q&A, exam preparations, and practice problems.
- **Graduate Students**: Referencing official degree regulations, thesis guidelines, and external literature.
- **Faculty / Admin**: Overseeing course directories, policy guidelines, and student study templates.

## 4. Product Domains
- **Learning Assistant**: Course content Q&A derived from course notes, slides, and syllabus outlines.
- **Campus Knowledge Assistant**: Official policy manuals, campus handbook rules, and administrative steps.
- **Academic Productivity Assistant**: Generator for study plans, revision schedules, and practice questions.

## 5. MVP Scope Boundaries

| Feature Category | In Scope (MVP) | Out of Scope (MVP) |
|---|---|---|
| **Auth** | JWT, bcrypt, path-safe folders | SSO, LDAP, MFA |
| **Ingestion** | Marker (PDF), Unstructured (DOCX/TXT) | LangGraph, Autonomous workflows, URL scraping |
| **Search** | Dense + Sparse (BM25) RRF | Knowledge Graphs, Semantic search over external web |
| **Citations** | Inline name, page, and section sync | Automatic OCR Correction, PDF writing |
| **Hallucination** | Sentence-level entailment checking | LLM multi-pass verification auditor |

## 6. Success Metrics
- **Performance**: End-to-end latency < 5.0 seconds (p95).
- **Grounding Rate**: 100% of generated facts must correspond to indexed citations.
- **Reliability**: 99.9% API availability.

## 7. The Golden Rule
> [!IMPORTANT]
> If evidence does not exist in the indexed knowledge base, the system MUST return the exact string:
> `"Information not found in the university knowledge base."`
> Under no circumstances may the system paraphrase this message or output model general knowledge.


## Related Documents
- [Project Context](PROJECT_CONTEXT.md)
- [Project Roadmap](ROADMAP.md)
