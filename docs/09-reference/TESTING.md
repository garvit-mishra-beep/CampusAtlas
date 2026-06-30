# Testing Architecture

## 1. Unit Testing
Unit tests target independent services and chunkers.
```bash
cd backend
python -m pytest tests/unit
```

## 2. Ingestion Workflow Integration Testing
Tests the structural-semantic chunker and Qdrant index creation workflows using local Temporal worker fixtures.
```bash
python -m pytest tests/integration
```

## 3. Grounding Verification & Hallucination Evaluations
Runs queries against a mock collection to ensure the Golden Rule returns exact responses when questions are ungrounded.
```bash
python -m pytest tests/evals
```

## 4. Load & Latency Scaling Tests
Uses Locust to test API query endpoint throughput under concurrent student loads.
```bash
locust -f tests/load/locustfile.py --headless -u 100 -r 10 --run-time 10m
```
Target: p95 latency < 5.0 seconds under 100 concurrent requests.
