# Content Governance Workflows

SLM enforces access control gates on document uploads:

```
[Document Upload Request]
           |
           v
   [Identify Tier]
           |
           +-----------------------+-----------------------+
           | Tier 1                | Tier 2                | Tier 3
           v                       v                       v
 [Admin Verification Sign-off] [Faculty Uploader Check] [No signature needed]
           |                       |                       |
           +-----------------------+-----------------------+
                                   |
                                   v
                      [Temporal Ingestion Trigger]
```

All modifications are audited in the relational history tables.


## Related Documents
- [Compliance Audits](AUDIT.md)
- [Data Privacy](../07-compliance/DATA_PRIVACY.md)
