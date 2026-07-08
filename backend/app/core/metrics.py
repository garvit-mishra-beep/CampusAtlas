"""In-process metrics collection using prometheus_client.

Exposes counters, histograms, and gauges for all the observability
workstreams. A /metrics endpoint (Prometheus text format) and a
/admin/system/metrics endpoint (JSON snapshot) are both available.
"""

import functools
import os
import time
from typing import Any

try:
    from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False
    # Stub types so the module can be imported without prometheus_client

    class Counter:
        def __init__(self, name, documentation, labelnames=None): self._v = 0
        def labels(self, **kwargs): return self
        def inc(self, n=1): self._v += n
        def _metric(self): return []

    class Histogram:
        def __init__(self, name, documentation, labelnames=None, buckets=None): pass
        def labels(self, **kwargs): return self
        def observe(self, n): pass

    class Gauge:
        def __init__(self, name, documentation, labelnames=None): self._v = 0
        def labels(self, **kwargs): return self
        def set(self, n): self._v = n
        def inc(self, n=1): self._v += n
        def dec(self, n=1): self._v -= n

    def generate_latest(): return b""
    CONTENT_TYPE_LATEST = "text/plain"


# ---------------------------------------------------------------------------
# API metrics
# ---------------------------------------------------------------------------
http_requests_total = Counter(
    "campusatlas_http_requests_total",
    "Total HTTP requests",
    labelnames=["method", "endpoint", "status"],
)

http_request_duration_seconds = Histogram(
    "campusatlas_http_request_duration_seconds",
    "HTTP request latency",
    labelnames=["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
)

http_requests_in_flight = Gauge(
    "campusatlas_http_requests_in_flight",
    "Concurrent HTTP requests",
)

# ---------------------------------------------------------------------------
# Retrieval metrics
# ---------------------------------------------------------------------------
retrieval_latency_seconds = Histogram(
    "campusatlas_retrieval_latency_seconds",
    "Full retrieval pipeline latency",
    labelnames=["stage"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

dense_retrieval_latency_seconds = Histogram(
    "campusatlas_dense_retrieval_latency_seconds",
    "Dense retrieval latency",
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

sparse_retrieval_latency_seconds = Histogram(
    "campusatlas_sparse_retrieval_latency_seconds",
    "Sparse retrieval latency",
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

hybrid_fusion_latency_seconds = Histogram(
    "campusatlas_hybrid_fusion_latency_seconds",
    "Hybrid fusion (RRF + re-rank) latency",
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)

retrieved_chunks_count = Histogram(
    "campusatlas_retrieved_chunks_count",
    "Number of chunks retrieved per query",
    buckets=(1, 3, 5, 10, 20, 50),
)

retrieved_context_length = Histogram(
    "campusatlas_retrieved_context_length",
    "Total context length (chars) per query",
    buckets=(100, 500, 1000, 2000, 5000, 10000, 20000),
)

unknown_question_counter = Counter(
    "campusatlas_unknown_questions_total",
    "Count of queries classified as unknown/out-of-scope",
)

# ---------------------------------------------------------------------------
# Generation metrics
# ---------------------------------------------------------------------------
generation_latency_seconds = Histogram(
    "campusatlas_generation_latency_seconds",
    "LLM generation latency (includes grounding + citation extraction)",
    buckets=(0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 15.0, 30.0, 60.0),
)

prompt_length_chars = Histogram(
    "campusatlas_prompt_length_chars",
    "Prompt length in characters",
    buckets=(100, 500, 1000, 2000, 5000, 10000, 20000, 50000),
)

completion_length_tokens = Histogram(
    "campusatlas_completion_length_tokens",
    "Completion length in tokens (approximated by chars / 4)",
    buckets=(10, 50, 100, 200, 500, 1000, 2000),
)

grounding_verification_time = Histogram(
    "campusatlas_grounding_verification_seconds",
    "Grounding verification latency",
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
)

citation_extraction_time = Histogram(
    "campusatlas_citation_extraction_seconds",
    "Citation extraction latency",
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
)

confidence_score = Histogram(
    "campusatlas_confidence_score",
    "Answer confidence score",
    buckets=(0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),
)

fallback_responses_total = Counter(
    "campusatlas_fallback_responses_total",
    "Count of fallback responses (Information not found...)",
)

# ---------------------------------------------------------------------------
# Ingestion metrics
# ---------------------------------------------------------------------------
documents_uploaded_total = Counter(
    "campusatlas_documents_uploaded_total",
    "Total documents uploaded",
)

documents_indexed_total = Counter(
    "campusatlas_documents_indexed_total",
    "Total documents successfully indexed",
)

documents_failed_total = Counter(
    "campusatlas_documents_failed_total",
    "Total documents that failed ingestion",
)

chunks_indexed_total = Counter(
    "campusatlas_chunks_indexed_total",
    "Total chunks indexed across all documents",
)

embedding_time_seconds = Histogram(
    "campusatlas_embedding_time_seconds",
    "Time spent generating embeddings per batch",
    buckets=(0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0),
)

indexing_time_seconds = Histogram(
    "campusatlas_indexing_time_seconds",
    "Time spent indexing (UPSERT) per batch",
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

# ---------------------------------------------------------------------------
# Infrastructure gauges (set from health checks)
# ---------------------------------------------------------------------------
infrastructure_status = Gauge(
    "campusatlas_infrastructure_status",
    "Status of infrastructure components (1=up, 0=down)",
    labelnames=["component"],
)

# application_info is a static-info gauge set once at startup
application_info = Gauge(
    "campusatlas_application_info",
    "Application metadata (version, build) - value is always 1",
    labelnames=["version", "python_version"],
)

application_uptime_seconds = Gauge(
    "campusatlas_uptime_seconds",
    "Application uptime in seconds",
)

_start_time: float = time.time()


def record_request(method: str, endpoint: str, status: int, duration: float) -> None:
    http_requests_total.labels(method=method, endpoint=endpoint, status=str(status)).inc()
    http_request_duration_seconds.labels(method=method, endpoint=endpoint).observe(duration)


def record_retrieval_latency(stage: str, duration: float) -> None:
    retrieval_latency_seconds.labels(stage=stage).observe(duration)


def record_generation_latency(duration: float) -> None:
    generation_latency_seconds.observe(duration)


def record_confidence(score: float) -> None:
    confidence_score.observe(score)


def get_metrics_text() -> bytes:
    if PROMETHEUS_AVAILABLE:
        return generate_latest()
    return b""


def get_metrics_json() -> dict[str, Any]:
    return {
        "uptime_seconds": time.time() - _start_time,
        "http_requests_total": get_counter_value(http_requests_total),
        "fallback_responses_total": get_counter_value(fallback_responses_total),
        "documents_uploaded_total": get_counter_value(documents_uploaded_total),
        "documents_indexed_total": get_counter_value(documents_indexed_total),
        "documents_failed_total": get_counter_value(documents_failed_total),
        "chunks_indexed_total": get_counter_value(chunks_indexed_total),
        "unknown_questions_total": get_counter_value(unknown_question_counter),
    }


def get_counter_value(counter: Counter) -> int:
    try:
        if hasattr(counter, '_value'):
            return int(counter._value.get())
        return 0
    except Exception:
        return 0


def get_requests_per_minute() -> float:
    uptime = time.time() - _start_time
    total = get_counter_value(http_requests_total)
    if uptime < 60:
        return total / max(uptime, 1) * 60
    return total / (uptime / 60)
