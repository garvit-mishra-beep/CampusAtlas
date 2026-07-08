'use client';

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useSessionStore } from "@/lib/sessionStore";
import { api } from "@/lib/api";

interface DocumentRecord {
  id: string;
  filename: string;
  status: string;
  department?: string;
  tier_level?: number;
  chunk_count?: number;
  created_at?: string;
  error_message?: string;
}

const statusConfig: Record<string, { bg: string; text: string; label: string }> = {
  pending: { bg: "bg-yellow-100", text: "text-yellow-800", label: "Pending" },
  processing: { bg: "bg-blue-100", text: "text-blue-800", label: "Processing" },
  indexed: { bg: "bg-green-100", text: "text-green-800", label: "Indexed" },
  failed: { bg: "bg-red-100", text: "text-red-800", label: "Failed" },
};

function StatusBadge({ status }: { status: string }) {
  const c = statusConfig[status];
  if (!c) return <span>{status}</span>;
  return (
    <span className={`px-2 py-1 text-xs font-medium rounded-full ${c.bg} ${c.text}`}>
      {c.label}
    </span>
  );
}

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const router = useRouter();
  const isAdmin = useSessionStore((s) => s.isAuthenticated() && s.user?.role === "admin");

  useEffect(() => {
    if (!isAdmin) {
      router.push("/login");
      return;
    }
    (async () => {
      try {
        const res = await api.get<{ documents: DocumentRecord[] }>("/admin/documents");
        setDocuments(res.documents ?? []);
      } catch (err: any) {
        setError(err.message || "Failed to load documents");
      } finally {
        setLoading(false);
      }
    })();
  }, [isAdmin, router]);

  if (loading) return <p className="text-gray-500">Loading documents…</p>;
  if (error) return <p className="text-red-600">{error}</p>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Documents</h1>
        <button
          onClick={() => router.push("/admin/upload")}
          className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
        >
          Upload
        </button>
      </div>

      {documents.length === 0 ? (
        <p className="text-gray-500">No documents yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full bg-white border border-gray-200 rounded-lg">
            <thead>
              <tr className="bg-gray-50 text-left text-sm text-gray-500">
                <th className="px-4 py-3 font-medium">Filename</th>
                <th className="px-4 py-3 font-medium">Department</th>
                <th className="px-4 py-3 font-medium">Tier</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Chunks</th>
                <th className="px-4 py-3 font-medium">Uploaded</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200 text-sm">
              {documents.map((doc) => (
                <tr key={doc.id}>
                  <td className="px-4 py-3 font-medium text-gray-900">{doc.filename}</td>
                  <td className="px-4 py-3 text-gray-500">{doc.department || "-"}</td>
                  <td className="px-4 py-3 text-gray-500">{doc.tier_level ?? "-"}</td>
                  <td className="px-4 py-3"><StatusBadge status={doc.status} /></td>
                  <td className="px-4 py-3 text-gray-500">{doc.chunk_count ?? "-"}</td>
                  <td className="px-4 py-3 text-gray-500">{doc.created_at ? new Date(doc.created_at).toLocaleDateString() : "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
