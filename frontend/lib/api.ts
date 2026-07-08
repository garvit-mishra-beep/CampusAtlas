import { useSessionStore } from "@/lib/sessionStore";
import { useRouter } from "next/navigation";

function getAuthHeaders(): Record<string, string> {
  const { token } = useSessionStore.getState();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (res.status === 401 && typeof window !== "undefined" && window.location.pathname !== "/login") {
    window.location.replace("/login");
    throw new Error("Unauthenticated");
  }
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API error ${res.status}: ${text}`);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  get: <T>(url: string) =>
    fetch(url, { method: "GET", headers: { ...getAuthHeaders() } }).then(handleResponse<T>),
  post: <T>(url: string, body?: any) =>
    fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...getAuthHeaders() },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }).then(handleResponse<T>),
  upload: <T>(url: string, formData: FormData) =>
    fetch(url, {
      method: "POST",
      headers: { ...getAuthHeaders() },
      body: formData,
    }).then(handleResponse<T>),
  put: <T>(url: string, body: any) =>
    fetch(url, {
      method: "PUT",
      headers: { "Content-Type": "application/json", ...getAuthHeaders() },
      body: JSON.stringify(body),
    }).then(handleResponse<T>),
  delete: <T>(url: string) =>
    fetch(url, { method: "DELETE", headers: { ...getAuthHeaders() } }).then(handleResponse<T>),
};