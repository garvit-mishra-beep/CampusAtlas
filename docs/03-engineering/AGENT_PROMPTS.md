# Service-Level Prompt Contracts

This document contains the prompt models used by specific pipeline roles.

## 1. Intent Classifier Stage
- **Input JSON**:
```json
{
  "query": "Is the student lounge open on weekends?"
}
```
- **Prompt**:
```
System: Classify the user query into one of three domains: 'learning_qa', 'campus_info', or 'productivity'.
Query: {query}
Class:
```
- **Output JSON**:
```json
{
  "class": "campus_info"
}
```

## 2. Reranker Score Formatting
- **Input Text**:
  - Query: "What is the policy on plagiarism?"
  - Doc Chunk: "Section 4.1: Academic integrity policies..."
- **Format**:
  Sent directly as sequence pairs `[Query, Text]` to the cross-encoder inference API.
- **Output JSON**:
```json
{
  "relevance_score": 0.942
}
```
