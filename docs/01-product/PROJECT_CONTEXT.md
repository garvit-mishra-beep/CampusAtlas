# Canonical Project Narrative: Project Context

## 1. Core Vision & Mission
SLM (Student Learning Machine) is designed as a secure institutional information layer. It replaces generic, hallucination-prone AI models with a strictly grounded, local, retrieval-first engine.

## 2. Institutional Content Governance Tiers
SLM organizes information into three distinct clearance levels:

- **Tier 1: Official Institutional Sources**
  * *Content*: University guidelines, student handbook, official course catalogs, exam procedures.
  * *Authority*: Changes must go through a formal administrative review.
- **Tier 2: Faculty/Course Materials**
  * *Content*: Lecture slides, faculty notes, problem sets, recommended syllabus definitions.
  * *Authority*: Owned and uploaded directly by department professors.
- **Tier 3: Reference/External Materials**
  * *Content*: Academic textbooks, peer-reviewed articles, external reference materials.
  * *Authority*: Accessible to augment student reading but weighted lower in search pipelines.

## 3. Strict Anti-Hallucination Policy
SLM assumes all general knowledge contained inside LLM parameters is potentially hallucinated. The platform implements a rigorous, two-pass retrieval architecture:
1. **First-Pass**: Restricts prompts to literal contexts retrieved from indexed university files.
2. **Second-Pass**: Simultaneously runs a sentence-level entailment classifier during the response stream. If any output statement is ungrounded in the context, it is intercepted and suppressed.

If there is no grounding context, the system returns:
`"Information not found in the university knowledge base."`
