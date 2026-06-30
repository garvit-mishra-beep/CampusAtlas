# Pipeline Service Roles (Not Autonomous Agents)

> [!NOTE]
> **MVP Design Constraint**: The SLM system explicitly excludes autonomous agents, LangGraph workflows, or self-correcting agent chains. 
> The terms below represent static service pipeline roles within our retrieval-generation architecture.

## 1. Ingestion Worker
- **Responsibility**: Processes uploaded files, performs structural parsing, splits files into chunks, and extracts tables.
- **Contract**:
  * *Input*: File UUID, bucket URL.
  * *Output*: List of structured text chunks with metadata payloads.

## 2. Retrieval Service
- **Responsibility**: Queries Qdrant dense/sparse indices and applies governance filter payloads.
- **Contract**:
  * *Input*: Query vector, sparse token vector, `tier_level` filter, `department` filter.
  * *Output*: Fused top 20 candidate document chunks.

## 3. Reranker Service
- **Responsibility**: Re-scores top candidates using a cross-encoder model.
- **Contract**:
  * *Input*: Student query, list of 20 text chunks.
  * *Output*: Re-ordered top 5 chunks.

## 4. Generation Service
- **Responsibility**: Calls vLLM endpoint using LiteLLM to stream the grounded response context.
- **Contract**:
  * *Input*: Grounding prompt template, user query, top 5 context chunks.
  * *Output*: Token stream.

## 5. Entailment Checker
- **Responsibility**: Checks if sentences in the generated stream are supported by context.
- **Contract**:
  * *Input*: Source context text, generated sentence.
  * *Output*: Entailment classification (`entails` | `contradicts` | `neutral`).
