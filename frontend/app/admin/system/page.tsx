'use client';

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useSessionStore } from "@/lib/sessionStore";
import { api } from "@/lib/api";

interface HealthCheck {
  status: string;
  latency_ms?: number;
  error?: string;
  last_checked?: number;
}

interface SystemHealth {
  status: string;
  uptime_seconds: number;
  version: string;
  checks: Record<string, HealthCheck>;
}

interface SystemMetrics {
  application: {
    version: string;
    uptime_seconds: number;
    python_version: string;
  };
  traffic: {
    total_requests: number;
    requests_per_minute: number;
    fallback_responses: number;
    unknown_questions: number;
  };
  ingestion: {
    documents_uploaded: number;
    documents_indexed: number;
    documents_failed: number;
  };
}

interface Alert {
  severity: string;
  title: string;
  message: string;
  value: string;
}

interface AlertsData {
  critical: Alert[];
  warning: Alert[];
  info: Alert[];
  total_alerts: number;
}

function fmtUptime(seconds: number): string {
  const d = Math.floor(seconds / 86400);
  const h = Math.floor((seconds % 86400) / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = Math.floor(seconds % 60);
  return `${d}d ${h}h ${m}m ${s}s`;
}

function StatusBadge({ status }: { status: string }) {
  const color =
    status === "ok" || status === "healthy" || status === "up"
      ? "bg-green-100 text-green-800"
      : status === "degraded" || status === "warning"
      ? "bg-yellow-100 text-yellow-800"
      : "bg-red-100 text-red-800";
  return <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${color}`}>{status}</span>;
}

function SeverityBadge({ severity }: { severity: string }) {
  const color =
    severity === "critical"
      ? "bg-red-100 text-red-800"
      : severity === "warning"
      ? "bg-yellow-100 text-yellow-800"
      : "bg-blue-100 text-blue-800";
  return <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${color}`}>{severity}</span>;
}

export default function AdminSystemPage() {
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [metrics, setMetrics] = useState<SystemMetrics | null>(null);
  const [alerts, setAlerts] = useState<AlertsData | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();
  const isAdmin = useSessionStore((s) => s.isAuthenticated() && s.user?.role === "admin");

  useEffect(() => {
    if (!isAdmin) {
      router.push("/login");
      return;
    }
    (async () => {
      try {
        const [h, m, a] = await Promise.all([
          api.get<SystemHealth>("/admin/system/health"),
          api.get<SystemMetrics>("/admin/system/metrics"),
          api.get<AlertsData>("/admin/system/alerts"),
        ]);
        setHealth(h);
        setMetrics(m);
        setAlerts(a);
      } catch {
        // Unavailable
      } finally {
        setLoading(false);
      }
    })();
  }, [isAdmin, router]);

  if (loading) return <p className="text-gray-500">Loading system dashboard…</p>;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">System Monitoring</h1>

      {/* System Overview */}
      <section>
        <h2 className="text-lg font-semibold text-gray-800 mb-3">System Overview</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">System Status</p>
            <p className="text-xl font-bold mt-1">
              {health ? <StatusBadge status={health.status} /> : "—"}
            </p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Version</p>
            <p className="text-xl font-bold mt-1">{health?.version || "—"}</p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Uptime</p>
            <p className="text-xl font-bold mt-1">
              {health ? fmtUptime(health.uptime_seconds) : "—"}
            </p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Health Score</p>
            <p className="text-xl font-bold mt-1">
              {health
                ? `${Object.values(health.checks).filter((c: HealthCheck) => c.status === "ok").length}/${Object.keys(health.checks).length}`
                : "—"}
            </p>
          </div>
        </div>
      </section>

      {/* Traffic */}
      <section>
        <h2 className="text-lg font-semibold text-gray-800 mb-3">Traffic</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Total Requests</p>
            <p className="text-2xl font-bold">{metrics?.traffic.total_requests ?? "—"}</p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Requests / Minute</p>
            <p className="text-2xl font-bold">{metrics?.traffic.requests_per_minute?.toFixed(1) ?? "—"}</p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Fallback Responses</p>
            <p className="text-2xl font-bold text-yellow-600">{metrics?.traffic.fallback_responses ?? "—"}</p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Unknown Questions</p>
            <p className="text-2xl font-bold text-yellow-600">{metrics?.traffic.unknown_questions ?? "—"}</p>
          </div>
        </div>
      </section>

      {/* Corpus */}
      <section>
        <h2 className="text-lg font-semibold text-gray-800 mb-3">Corpus</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Documents Uploaded</p>
            <p className="text-2xl font-bold">{metrics?.ingestion.documents_uploaded ?? "—"}</p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Documents Indexed</p>
            <p className="text-2xl font-bold text-green-600">{metrics?.ingestion.documents_indexed ?? "—"}</p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Documents Failed</p>
            <p className="text-2xl font-bold text-red-600">{metrics?.ingestion.documents_failed ?? "—"}</p>
          </div>
        </div>
      </section>

      {/* AI Quality */}
      <section>
        <h2 className="text-lg font-semibold text-gray-800 mb-3">AI Quality</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Fallback Responses</p>
            <p className="text-2xl font-bold">{metrics?.traffic.fallback_responses ?? "—"}</p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Unknown Question Rate</p>
            <p className="text-2xl font-bold">
              {metrics && metrics.traffic.total_requests > 0
                ? `${((metrics.traffic.unknown_questions / metrics.traffic.total_requests) * 100).toFixed(1)}%`
                : "—"}
            </p>
          </div>
        </div>
      </section>

      {/* Infrastructure */}
      <section>
        <h2 className="text-lg font-semibold text-gray-800 mb-3">Infrastructure</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {health &&
            Object.entries(health.checks).map(([name, check]: [string, HealthCheck]) => (
              <div key={name} className="bg-white p-4 rounded-lg border border-gray-200">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-medium text-gray-700 capitalize">{name.replace(/_/g, " ")}</p>
                  <StatusBadge status={check.status} />
                </div>
                <p className="text-xs text-gray-500 mt-1">
                  {check.latency_ms !== undefined ? `${check.latency_ms.toFixed(0)}ms` : ""}
                  {check.error ? ` — ${check.error}` : ""}
                </p>
              </div>
            ))}
        </div>
      </section>

      {/* Alerts */}
      <section>
        <h2 className="text-lg font-semibold text-gray-800 mb-3">
          Alerts {alerts && alerts.total_alerts > 0 && `(${alerts.total_alerts})`}
        </h2>
        {alerts && alerts.total_alerts > 0 ? (
          <div className="space-y-2">
            {[...alerts.critical, ...alerts.warning, ...alerts.info].map((alert, i) => (
              <div key={i} className="bg-white p-4 rounded-lg border border-gray-200 flex items-start gap-3">
                <SeverityBadge severity={alert.severity} />
                <div className="flex-1">
                  <p className="text-sm font-medium text-gray-900">{alert.title}</p>
                  <p className="text-xs text-gray-600">{alert.message}</p>
                </div>
                <p className="text-xs font-mono text-gray-400">{alert.value}</p>
              </div>
            ))}
          </div>
        ) : (
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">No active alerts. All systems operational.</p>
          </div>
        )}
      </section>
    </div>
  );
}
