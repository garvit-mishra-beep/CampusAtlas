'use client';

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useSessionStore } from "@/lib/sessionStore";
import { api } from "@/lib/api";

interface Stats {
  total_documents: number;
  indexed_documents: number;
  pending_documents: number;
  failed_documents: number;
  total_chunks: number;
  by_department: Record<string, number>;
  last_ingestion: string | null;
}

export default function AdminDashboard() {
  const [stats, setStats] = useState<Stats | null>(null);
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
        const res = await api.get<any>("/admin/corpus/stats");
        setStats(res as Stats);
      } catch {
        // Stats unavailable
      } finally {
        setLoading(false);
      }
    })();
  }, [isAdmin, router]);

  if (loading) return <p className="text-gray-500">Loading dashboard…</p>;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Admin Dashboard</h1>

      {stats && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Total Documents</p>
            <p className="text-2xl font-bold">{stats.total_documents}</p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Indexed</p>
            <p className="text-2xl font-bold text-green-600">{stats.indexed_documents}</p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Pending</p>
            <p className="text-2xl font-bold text-yellow-600">{stats.pending_documents}</p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Failed</p>
            <p className="text-2xl font-bold text-red-600">{stats.failed_documents}</p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Total Chunks</p>
            <p className="text-2xl font-bold">{stats.total_chunks}</p>
          </div>
          <div className="bg-white p-4 rounded-lg border border-gray-200">
            <p className="text-sm text-gray-500">Last Ingestion</p>
            <p className="text-sm font-mono">
              {stats.last_ingestion
                ? new Date(stats.last_ingestion).toLocaleString()
                : "—"}
            </p>
          </div>
        </div>
      )}

      <div className="flex gap-4">
        <button
          onClick={() => router.push("/admin/upload")}
          className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
        >
          Upload Document
        </button>
        <button
          onClick={() => router.push("/admin/documents")}
          className="px-4 py-2 bg-gray-200 text-gray-800 rounded-md hover:bg-gray-300"
        >
          View Documents
        </button>
      </div>
    </div>
  );
}
