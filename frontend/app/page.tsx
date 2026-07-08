'use client';

import Link from "next/link";
import { useSessionStore } from "@/lib/sessionStore";

export default function Home() {
  const { user } = useSessionStore();
  const isAuthenticated = useSessionStore((s) => s.isAuthenticated());

  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-gray-50 p-8">
      <h1 className="mb-4 text-4xl font-bold text-gray-900">
        CampusAtlas
      </h1>
      <p className="text-center text-xl text-gray-600 mb-6">
        Student Learning Machine
      </p>

      {!isAuthenticated ? (
        <>
          <p className="text-lg text-gray-500">
            Please sign in to access the system.
          </p>
          <Link
            href="/login"
            className="inline-block px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
          >
            Sign in
          </Link>
        </>
      ) : (
        <>
          <p className="text-lg text-gray-600">
            Welcome, {user?.username} {user?.role === 'admin' ? '(Admin)' : ''}
          </p>
          <div className="mt-6 space-x-4">
            <Link
              href="/chat"
              className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
            >
              Go to Chat
            </Link>
            {user?.role === 'admin' && (
              <>
                <Link
                  href="/admin"
                  className="px-4 py-2 bg-green-600 text-white rounded hover:bg-green-700"
                >
                  Admin Dashboard
                </Link>
                <Link
                  href="/admin/documents"
                  className="ml-4 px-4 py-2 bg-green-600 text-white rounded hover:bg-green-700"
                >
                  Manage Documents
                </Link>
              </>
            )}
          </div>
        </>
      )}
    </main>
  );
}