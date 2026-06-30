# Chaos Engineering Scenarios

This document outlines planned system resilience evaluations.

## 1. Redis Down Scenario
- **Failure**: Kill Redis container during active querying.
- **Expected Behavior**: Cache layer is skipped; queries fallback directly to Qdrant searches. 
- **Recovery**: Docker restarts the Redis container; normal operations resume.

## 2. vLLM Container Loss
- **Failure**: Disconnect Modal GPU nodes.
- **Expected Behavior**: API returns a 503 service error. The system must **never** return ungrounded responses.
