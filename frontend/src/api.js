export const BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
export async function api(path, { method = "GET", body, token } = {}) {
  const res = await fetch(BASE + path, { method,
    headers: { "Content-Type": "application/json", ...(token ? { "X-Reviewer-Token": token } : {}) },
    body: body ? JSON.stringify(body) : undefined });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(typeof data?.detail === "string" ? data.detail : `HTTP ${res.status}`);
  return data;
}
export const NAMES = { standard_retry: "Standard retry", exponential_backoff: "Exponential backoff", circuit_breaker: "Circuit breaker" };
export const COLORS = { standard_retry: "#ffb020", exponential_backoff: "#4cc9f0", circuit_breaker: "#12b5a0" };
