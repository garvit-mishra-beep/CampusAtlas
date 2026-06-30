# Document Integrity & Ingestion Threat Model

To protect the knowledge base from data poisoning and malicious document uploads:

## 1. Ingestion Integrity Rules
- **Checksum Verification**: Every document must compute a SHA-256 hash. Duplicate checksum uploads are rejected.
- **Tier-1 Approval Gates**: Uploads to Tier 1 (Official Policies) require admin digital signature validation.

## 2. Quarantine Procedures
Documents with formatting mismatches or parse failures are isolated in `AWS S3 /quarantine/` directories.
