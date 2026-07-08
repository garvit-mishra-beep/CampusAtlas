'use client';

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useSessionStore } from "@/lib/sessionStore";
import { api } from "@/lib/api";
import { Button } from "@/components/Button";
import { Input } from "@/components/Input";

type UploadStatus = "idle" | "uploading" | "processing" | "success" | "error";

interface DepartmentOption {
  value: string;
  label: string;
}

export default function UploadPage() {
  const [file, setFile] = useState<File | null>(null);
  const [filename, setFilename] = useState("");
  const [tierLevel, setTierLevel] = useState<string | null>(null);
  const [departmentValue, setDepartmentValue] = useState<string>("");
  const [departmentOptions, setDepartmentOptions] = useState<DepartmentOption[]>(
    []
  );
  const [uploadStatus, setUploadStatus] = useState<UploadStatus>("idle");
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [documentId, setDocumentId] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [progressMessage, setProgressMessage] = useState<string | null>(null);
  const [chunkCount, setChunkCount] = useState<number | null>(null);
  const [isPolling, setIsPolling] = useState(false);
  const [retryCount, setRetryCount] = useState(0);
  const router = useRouter();
  const isAdmin = useSessionStore((s) => s.isAuthenticated() && s.user?.role === "admin");

  const MAX_UPLOAD_SIZE = 50 * 1024 * 1024; // 50 MB
  const ACCEPTED_EXTENSIONS = [".pdf", ".docx", ".txt"];

  // Fetch department list for the dropdown
  useEffect(() => {
    if (!isAdmin) return;
    (async () => {
      try {
        const stats = await api.get<any>("/admin/corpus/stats");
        const opts = Object.entries(stats.by_department ?? {}).map(
          ([dept, count]) => ({
            value: dept,
            label: `${dept} (${count} docs)`,
          })
        );
        setDepartmentOptions([{ value: "", label: "– Select department –" }, ...opts]);
      } catch (err) {
        // If we can't fetch, just show an empty dropdown; user can still type
        console.warn("Could not fetch department list", err);
        setDepartmentOptions([{ value: "", label: "– Select department –" }]);
      }
    })();
  }, [isAdmin]);

  // Handle file drop or select
  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (files && files.length > 0) setFile(files[0]);
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    const dt = e.dataTransfer;
    if (dt.files && dt.files.length > 0) setFile(dt.files[0]);
  };

  const handleDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
  };

  // Validate file before uploading
  const validateFile = (file: File): string | null => {
    const ext = `.${file.name.split(".").pop()?.toLowerCase() ?? ""}`;
    if (!ACCEPTED_EXTENSIONS.includes(ext)) {
      return `Unsupported file type. Accepted: ${ACCEPTED_EXTENSIONS.join(", ")}`;
    }
    if (file.size > MAX_UPLOAD_SIZE) {
      return `File too large. Max size is ${MAX_UPLOAD_SIZE / (1024 * 1024)} MB`;
    }
    return null;
  };

  // Start upload
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setUploadError("Please select a file");
      return;
    }
    if (!tierLevel) {
      setUploadError("Please select a tier level");
      return;
    }
    const dept = departmentValue.trim();
    if (!dept) {
      setUploadError("Please enter or select a department");
      return;
    }

    const fileError = validateFile(file);
    if (fileError) {
      setUploadError(fileError);
      return;
    }

    setUploadStatus("uploading");
    setUploadError(null);
    setProgressMessage("Uploading file…");
    setRetryCount(0);

    const form = new FormData();
    form.append("file", file);
    form.append("tier_level", tierLevel);
    form.append("department", dept);

    try {
      const res = await api.upload<{ document_id: string; status: string }>(
        "/admin/documents/upload",
        form
      );
      setDocumentId(res.document_id);
      setUploadStatus("processing");
      setStatus(res.status);
      setPollingStatus();
    } catch (err: any) {
      setUploadError(
        err.message || "Upload failed"
      );
      setUploadStatus("error");
    }
  };

  // Poll the status endpoint with exponential backoff
  const pollStatus = async () => {
    if (!documentId) return;
    setIsPolling(true);
    try {
      const res = await api.get<any>(
        `/admin/documents/${documentId}/status`
      );
      setStatus(res.data.status);
      setProgressMessage(
        res.data.progress_message || undefined
      );
      setChunkCount(res.data.chunk_count ?? null);

      if (res.data.status === "indexed") {
        setUploadStatus("success");
        setIsPolling(false);
        return;
      }
      if (res.data.status === "failed") {
        setUploadStatus("error");
        setUploadError(
          res.data.error_message ||
            "Document indexing failed"
        );
        setIsPolling(false);
        return;
      }
      // Still processing – schedule next poll with backoff
      const delay = Math.min(1000 * 2 ** retryCount, 30_000); // 2s,4s,8s,16s,30s...
      setTimeout(pollStatus, delay);
      setRetryCount((c) => c + 1);
    } catch (err: any) {
      setUploadStatus("error");
      setUploadError(
        err.message || "Failed to check status"
      );
      setIsPolling(false);
    }
  };

  const setPollingStatus = () => {
    pollStatus(); // first poll immediately
  };

  const handleRetry = () => {
    setUploadStatus("idle");
    setFile(null);
    setFilename("");
    setTierLevel(null);
    setDepartmentValue("");
    setDocumentId(null);
    setStatus(null);
    setProgressMessage(null);
    setChunkCount(null);
    setIsPolling(false);
    setRetryCount(0);
    setUploadError(null);
  };

  const uploadSection = uploadStatus !== "idle" || file ? (
    <>
      {/* Upload in progress */}
      {uploadStatus === "uploading" && (
        <div className="text-center py-8">
          <p className="text-sm text-gray-500">Uploading file…</p>
        </div>
      )}

      {/* Processing / polling */}
      {(uploadStatus === "processing" || uploadStatus === "success") && (
        <div className="space-y-4">
          <div className="border-l-4 border-blue-500 bg-blue-50 p-4">
            <p className="font-medium text-blue-800">
              {progressMessage || "Processing document…"}
            </p>
            {status && (
              <p className="text-xs text-gray-500 mt-1">
                Status: {status}
              </p>
            )}
          </div>

          {uploadStatus === "success" && (
            <>
              <div className="text-center py-6">
                <p className="text-green-600 font-medium">
                  Document indexed successfully!
                </p>
                {chunkCount !== null && (
                  <p className="text-sm text-gray-500 mt-2">
                    {chunkCount} text chunks indexed
                  </p>
                )}
              </div>
              <div className="text-center">
                <Button
                  variant="outline"
                  onClick={() => router.push("/admin/documents")}
                >
                  View all documents
                </Button>
              </div>
            </>
          )}
        </div>
      )}

      {/* Error state */}
      {uploadStatus === "error" && (
        <div className="border-l-4 border-red-500 bg-red-50 p-4">
          <p className="font-medium text-red-800">
            Upload failed
          </p>
          {uploadError && (
            <p className="mt-2 text-sm text-red-600">{uploadError}</p>
          )}
          <div className="mt-4 flex justify-end">
            <Button variant="outline" onClick={handleRetry}>
              Try again
            </Button>
            <Button
              onClick={() => {
                setUploadStatus("idle");
                setFile(null);
                setFilename("");
                setTierLevel(null);
                setDepartmentValue("");
                setDocumentId(null);
                setStatus(null);
                setProgressMessage(null);
                setChunkCount(null);
                setIsPolling(false);
                setRetryCount(0);
                setUploadError(null);
              }}
            >
              Cancel
            </Button>
          </div>
        </div>
      )}
    </>
  ) : (
    <div className="space-y-6">
      <div className="border-2 border-dashed border-gray-300 rounded-lg p-12 text-center hover:border-gray-400 transition-colors"
           onDragOver={handleDragOver}
           onDragLeave={handleDragOver}
           onDrop={handleDrop}>
        <p className="text-sm text-gray-500 mb-2">
          Drag & drop a file here, or
        </p>
        <label className="btn btn-ghost btn-xs">
          Browse files
          <input
            type="file"
            accept={ACCEPTED_EXTENSIONS.join(",")}
            style={{ display: "none" }}
            onChange={handleFileChange}
          />
        </label>
        <p className="text-xs text-gray-500 mt-2">
          Accepted: PDF, DOCX, TXT • Max size: 50 MB
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Tier Level
            </label>
            <select
              value={tierLevel ?? ""}
              onChange={(e) => setTierLevel(e.target.value || null)}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">Select tier level</option>
              <option value="1">
                Tier 1 – Official university documents, require admin approval to activate
              </option>
              <option value="2">
                Tier 2 – Publiclyavailable information, e.g., public websites, press releases
              </option>
              <option value="3">
                Tier 3 – Internal working documents, e.g., drafts, internal emails
              </option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Department
            </label>
            <div className="relative">
              <select
                value={departmentValue}
                onChange={(e) => setDepartmentValue(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  {departmentOptions.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        <div className="flex items-center justify-between">
          <Button type="submit">
            Upload Document
          </Button>
          {uploadError && (
            <Button variant="outline" onClick={handleRetry} size="xs">
              Try again
            </Button>
          )}
        </div>
      </form>

      {uploadError && (
        <p className="text-sm text-red-600">{uploadError}</p>
      )}
    </div>
  );

  return (
    <div className="space-y-6">
      {uploadSection}
    </div>
  );
}