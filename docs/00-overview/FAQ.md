# Frequently Asked Questions (FAQ)

### Why isn't SLM a chatbot?
SLM is an academic reference engine. Unlike conversational chatbots, SLM does not have open-ended conversations. If information cannot be found in the knowledge base, it returns `"Information not found in the university knowledge base."` to prevent hallucinations.

### What happens if a document isn't indexed yet?
The document is uploaded, and the ingestion status is set to `queued` or `parsing`. Until the Temporal workflow completes and vectors are upserted to Qdrant, queries will not locate facts from this document.

### Why does it say "Information not found..."?
This means that neither dense vector search nor sparse BM25 search located chunks with relevance scores above the `0.35` threshold.

### How are citations verified?
The system maps generated sentences back to retrieved chunks and verifies matching page numbers and filenames.
