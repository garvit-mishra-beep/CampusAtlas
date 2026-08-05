"""Alert rules (brief §6) — threshold evaluation over the registry.

Pure and deterministic: given the current metrics snapshot (and optional readiness
+ queue depth), it returns the firing alerts with severity. Alerts for governance
failures, hallucinations, and citation failures fire the moment the corresponding
signal is non-zero — these are the incidents that must never pass silently.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from app.core.config import ObservabilitySettings
from app.observability.registry import MetricsRegistry


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass(frozen=True, slots=True)
class Alert:
    name: str
    severity: Severity
    message: str
    value: float
    threshold: float

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "severity": self.severity.value,
            "message": self.message,
            "value": round(self.value, 4),
            "threshold": self.threshold,
        }


class AlertEngine:
    def __init__(self, settings: ObservabilitySettings) -> None:
        self._s = settings

    def evaluate(
        self,
        registry: MetricsRegistry,
        *,
        readiness: dict[str, bool] | None = None,
        queue_length: int | None = None,
    ) -> list[Alert]:
        alerts: list[Alert] = []

        hist = registry.histogram("campusatlas_api_request_duration_ms")
        p95 = hist.percentile(95) if hist else 0.0
        if p95 > self._s.latency_p95_alert_ms:
            alerts.append(
                Alert(
                    "high_latency",
                    Severity.WARNING,
                    "API p95 latency high",
                    p95,
                    self._s.latency_p95_alert_ms,
                )
            )

        total = registry.counter_value("campusatlas_api_requests_total")
        errors = registry.counter_value("campusatlas_api_errors_total")
        rate = (errors / total) if total else 0.0
        if rate > self._s.error_rate_alert:
            alerts.append(
                Alert(
                    "high_error_rate",
                    Severity.CRITICAL,
                    "API error rate high",
                    rate,
                    self._s.error_rate_alert,
                )
            )

        unsupported = registry.gauge_value("campusatlas_grounded_generation_unsupported_sentences")
        if unsupported > 0:
            alerts.append(
                Alert(
                    "hallucination_detected",
                    Severity.CRITICAL,
                    "Unsupported claim generated",
                    unsupported,
                    0.0,
                )
            )

        fabricated = registry.gauge_value("campusatlas_grounded_generation_fabricated_citations")
        if fabricated > 0:
            alerts.append(
                Alert(
                    "citation_failure",
                    Severity.CRITICAL,
                    "Fabricated citation detected",
                    fabricated,
                    0.0,
                )
            )

        governance = registry.counter_value("campusatlas_governance_failures_total")
        if governance > 0:
            alerts.append(
                Alert(
                    "governance_failure",
                    Severity.CRITICAL,
                    "Governance leak detected",
                    governance,
                    0.0,
                )
            )

        regressions = registry.counter_value("campusatlas_evaluation_regressions_total")
        if regressions > 0:
            alerts.append(
                Alert(
                    "evaluation_regression",
                    Severity.WARNING,
                    "Evaluation regression",
                    regressions,
                    0.0,
                )
            )

        if queue_length is not None and queue_length > self._s.queue_backlog_alert:
            alerts.append(
                Alert(
                    "queue_backlog",
                    Severity.WARNING,
                    "Job queue backlog",
                    float(queue_length),
                    float(self._s.queue_backlog_alert),
                )
            )

        for component, severity, name in (
            ("database", Severity.CRITICAL, "database_unavailable"),
            ("redis", Severity.CRITICAL, "cache_unavailable"),
            ("storage", Severity.WARNING, "storage_unavailable"),
            ("queue", Severity.WARNING, "worker_unavailable"),
        ):
            if readiness is not None and not readiness.get(component, True):
                alerts.append(Alert(name, severity, f"{component} not reachable", 0.0, 1.0))

        return alerts
