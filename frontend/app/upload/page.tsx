"use client";

import { useState } from "react";

export default function UploadPage() {
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [documentId, setDocumentId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      setFile(e.target.files[0]);
      setError(null);
      setStatus(null);
      setDocumentId(null);
    }
  };

  const handleUpload = async () => {
    if (!file) {
      setError("Please select a file");
      return;
    }

    setUploading(true);
    setError(null);
    setStatus("Uploading...");

    const formData = new FormData();
    formData.append("file", file);

    // Optional headers for user (if using auth)
    // const token = localStorage.getItem("token");
    // const headers = token ? { Authorization: `Bearer ${token}` } : {};

    try {
      const response = await fetch("/api/documents/upload", {
        method: "POST",
        body: formData,
        // headers,
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Upload failed");
      }

      const data = await response.json();
      setDocumentId(data.document_id);
      setStatus("Processing...");
      // Optionally poll for status updates
      pollStatus(data.document_id);
    } catch (err: any) {
      setError(err.message || "Unknown error");
      setStatus(null);
    } finally {
      setUploading(false);
    }
  };

  const pollStatus = async (docId: string) => {
    let attempts = 0;
    const maxAttempts = 30; // ~30 seconds with 1s interval
    const checkStatus = async () => {
      try {
        const resp = await fetch(`/api/documents/${docId}`);
        if (!resp.ok) {
          throw new Error("Failed to fetch status");
        }
        const data = await resp.json();
        setStatus(data.status);
        if (data.status === "indexed" || data.status === "failed") {
          clearInterval(interval);
          if (data.status === "failed") {
            setError("Processing failed");
          }
        }
      } catch (e) {
        console.error("Error polling status:", e);
        setStatus("Error checking status");
        clearInterval(interval);
      }
    };

    const interval = setInterval(checkStatus, 1000);
    checkStatus(); // immediate first check
  };

  return (
    <div className="max-w-xl mx-auto p-6">
      <h1 className="mb-4 text-2xl font-bold">Upload Document</h1>
      <p className="mb-6 text-gray-600">
        Upload a PDF, DOCX, or TXT file to start the ingestion pipeline.
      </p>

      <div className="mb-4">
        <label className="block text-sm font-medium mb-2">
          Select file
        </label>
        <input
          type="file"
          accept=".pdf,.docx,.txt"
          className="block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4
            file:rounded file:border-0 file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
          onChange={handleFileChange}
          disabled={uploading}
        />
        {file && (
          <p className="mt-2 text-sm text-gray-500">
            Selected: {file.name} ({Math.round(file.size / 1024)} KB)
          </p>
        )}
      </div>

      <button
        onClick={handleUpload}
        disabled={!file || uploading}
        className="w-flex items-center justify-center px-4 py-2 bg-blue-600 text-white
          rounded disabled:opacity-50 hover:bg-blue-700 transition-colors"
      >
        {uploading ? (
          <>
            <svg className="mr-2 h-4 w-4 animate-spin" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
              <path className="opacity-75" fill="none" stroke="currentColor" strokeWidth="4" d="M4 12a8 8 0 018-8v8H4z"></path>
            </svg>
            Uploading...
          </>
        ) : (
          <span>Upload</span>
        )}
      </button>

      {error && (
        <div className="mt-4 p-3 bg-red-100 text-red-800 rounded">
          <strong>Error:</strong> {error}
        </div>
      )}

      {status && !uploading && (
        <div className="mt-4 p-3 bg-blue-50 text-blue-800 rounded">
          <strong>Status:</strong> {status}
          {documentId && (
            <span className="ml-2 text-sm">
              (Document ID: {documentId.substring(0, 8)}...)
            </span>
          )}
        </div>
      )}

      {documentId && !uploading && status === "indexed" && (
        <div className="mt-4 p-3 bg-green-50 text-green-800 rounded">
          <strong>Success!</strong> Document has been indexed.
          <br />
          Document ID: <code className="bg-gray-200 px-1 rounded">{documentId}</code>
        </div>
      )}
    </div>
  );
}