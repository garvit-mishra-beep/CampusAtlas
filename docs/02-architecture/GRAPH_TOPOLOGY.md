# Data Pipeline Topologies (DAGs)

> [!IMPORTANT]
> **Orchestration Clarification**: SLM does not use LangGraph or runtime knowledge graphs. 
> The diagrams below depict standard sequential pipeline DAGs (directed acyclic graphs) executed by FastAPI and Temporal.

## 1. Ingestion DAG (Temporal.io workflow steps)
```
[Document Uploaded]
       |
       v
[Save Metadata to Postgres & upload to S3]
       |
       v
[Trigger Temporal Ingestion Workflow]
       |
       +-------------------+-------------------+
       |                                       |
       v (PDF)                                 v (DOCX/TXT)
[Marker Parser Worker]                [Unstructured Parser Worker]
       |                                       |
       +-------------------+-------------------+
                           |
                           v
              [Structural-Semantic Chunker]
                           |
                           v
             [BAAI/bge-large-en-v1.5 Embedding]
                           |
                           v
                [Qdrant Index Upsert]
```

## 2. Query Pipeline DAG (FastAPI query route)
```
[Student Query]
       |
       v
[Intent Classifier]
       |
[Retrieve: Dense (Qdrant) + Sparse (BM25)]
       |
[Reciprocal Rank Fusion (RRF)]
       |
[Reranker (BGE Reranker v2)] ---> Check Score > 0.35?
       |                                |
       + (Yes)                          + (No) ----> [Golden Rule Error]
       v                                                     |
[LiteLLM / vLLM Stream]                                      v
       |                                        "Information not found..."
[Concurrent Entailment check]
       |
[Streamed Answer to Client]
```
