# Compliance & Search Auditing

To maintain trust and evaluate RAG answer alignments:

## 1. Logged Parameters
Every generation query logs the following records to PostgreSQL:
- User ID.
- Source documents retrieved.
- Re-ranking scores.
- Grounding evaluation results.

## 2. Log Retention
Audit logs are stored in PostgreSQL for **180 days** before being archived.

## 3. Review Access
Department heads can audit queries to investigate dispute reports.
