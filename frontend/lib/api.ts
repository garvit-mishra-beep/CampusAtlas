/**
 * API client configuration.
 *
 * Phase 1: only the base URL is defined. The typed API client (query, document
 * management, audit log) is added in later phases against the backend contract
 * in docs/03_ARCHITECTURE.md §10. Kept here so components never hardcode URLs.
 */
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export const API_V1_BASE_URL = `${API_BASE_URL}/api/v1`;
