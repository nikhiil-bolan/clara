const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL || (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : "")).replace(/\/$/, "");

export function getApiUrl(path: string): string {
  if (!API_BASE) {
    throw new Error("CLARA API is not configured. Set NEXT_PUBLIC_API_BASE_URL before starting the frontend.");
  }
  return `${API_BASE}${path}`;
}

type RequestOptions = { method?: string; body?: unknown; auth?: boolean; retry?: boolean };
export type ClaraUser = { id: string; email: string; display_name: string | null; status: string; plan: "free" | "pro" | "plus"; created_at: string };
export type TokenResponse = { access_token: string; refresh_token: string; token_type: string; expires_in: number; user: ClaraUser };
export type ClaraDocument = { id: string; title: string; current_text: string | null; character_count: number; created_at: string; updated_at: string };
export type DocumentList = { items: ClaraDocument[]; total: number; limit: number; offset: number };
export type ProcessingJob = { id: string; document_id: string; feature: string; status: string; input_text: string; output_text: string | null; result_metadata: Record<string, unknown> | null; error_message: string | null; created_at: string; completed_at: string | null };

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); this.name = "ApiError"; }
}

export function getAccessToken() { return typeof window === "undefined" ? "" : localStorage.getItem("clara_access_token") || ""; }
export function getRefreshToken() { return typeof window === "undefined" ? "" : localStorage.getItem("clara_refresh_token") || ""; }
export function saveTokens(data: TokenResponse) {
  localStorage.setItem("clara_access_token", data.access_token);
  localStorage.setItem("clara_refresh_token", data.refresh_token);
  localStorage.setItem("clara_user", JSON.stringify(data.user));
}
export function clearTokens() {
  if (typeof window === "undefined") return;
  localStorage.removeItem("clara_access_token");
  localStorage.removeItem("clara_refresh_token");
  localStorage.removeItem("clara_user");
}
export function getStoredUser(): ClaraUser | null {
  if (typeof window === "undefined") return null;
  try { const raw = localStorage.getItem("clara_user"); return raw ? JSON.parse(raw) as ClaraUser : null; } catch { return null; }
}

let refreshInFlight: Promise<boolean> | null = null;

async function refreshSession(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight;
  const refresh_token = getRefreshToken();
  if (!refresh_token) return false;
  refreshInFlight = (async () => {
    try {
      const response = await fetch(getApiUrl("/api/v1/auth/refresh"), {
        method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ refresh_token }), cache: "no-store",
      });
      if (!response.ok) { clearTokens(); return false; }
      const data = await response.json() as TokenResponse;
      saveTokens(data);
      return true;
    } catch { return false; }
  })();
  try { return await refreshInFlight; }
  finally { refreshInFlight = null; }
}

export async function api<T = void>(path: string, options: RequestOptions = {}): Promise<T> {
  const perform = async () => {
    const headers: Record<string, string> = { Accept: "application/json" };
    if (options.body !== undefined) headers["Content-Type"] = "application/json";
    if (options.auth !== false && getAccessToken()) headers.Authorization = `Bearer ${getAccessToken()}`;
    let response: Response;
    try {
      response = await fetch(getApiUrl(path), {
        method: options.method || "GET", headers,
        body: options.body === undefined ? undefined : JSON.stringify(options.body), cache: "no-store",
      });
    } catch {
      throw new Error(`Cannot reach the CLARA API. Start the backend and check NEXT_PUBLIC_API_BASE_URL.`);
    }
    if (response.status === 204) return undefined as T;
    const raw = await response.text();
    let data: unknown = null;
    try { data = raw ? JSON.parse(raw) : null; } catch { data = raw; }
    if (!response.ok) {
      const detail = data && typeof data === "object" && "detail" in data ? (data as { detail?: unknown }).detail : null;
      const message = typeof detail === "string" ? detail : `Request failed (${response.status}).`;
      throw new ApiError(message, response.status);
    }
    return data as T;
  };

  try { return await perform(); }
  catch (error) {
    if (error instanceof ApiError && error.status === 401 && options.auth !== false && options.retry !== false) {
      const refreshed = await refreshSession();
      if (refreshed) return api<T>(path, { ...options, retry: false });
      clearTokens();
    }
    throw error;
  }
}

export const authApi = {
  login: (email: string, password: string) => api<TokenResponse>("/api/v1/auth/login", { method: "POST", auth: false, body: { email, password } }),
  register: (email: string, password: string, display_name: string) => api<TokenResponse>("/api/v1/auth/register", { method: "POST", auth: false, body: { email, password, display_name: display_name || null } }),
  me: () => api<ClaraUser>("/api/v1/auth/me"),
  logout: () => api<void>("/api/v1/auth/logout", { method: "POST" }),
};

export async function uploadFiles<T>(path: string, form: FormData): Promise<T> {
  const send = async () => {
    const headers: Record<string, string> = { Accept: "application/json" };
    if (getAccessToken()) headers.Authorization = `Bearer ${getAccessToken()}`;
    const response = await fetch(`${API_BASE}${path}`, { method: "POST", headers, body: form, cache: "no-store" });
    const raw = await response.text();
    let data: unknown = null;
    try { data = raw ? JSON.parse(raw) : null; } catch { data = raw; }
    if (!response.ok) {
      const detail = data && typeof data === "object" && "detail" in data ? (data as { detail?: unknown }).detail : null;
      throw new ApiError(typeof detail === "string" ? detail : `Upload failed (${response.status}).`, response.status);
    }
    return data as T;
  };
  try { return await send(); }
  catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      const refreshed = await refreshSession();
      if (refreshed) return send();
      clearTokens();
    }
    throw error;
  }
}

export async function downloadFile(path: string, filename: string): Promise<void> {
  const response = await fetch(`${API_BASE}${path}`, { headers: { Authorization: `Bearer ${getAccessToken()}` }, cache: "no-store" });
  if (!response.ok) {
    let message = `Download failed (${response.status}).`;
    try { const data = await response.json(); if (typeof data.detail === "string") message = data.detail; } catch { /* use fallback */ }
    throw new Error(message);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a"); anchor.href = url; anchor.download = filename; anchor.click();
  URL.revokeObjectURL(url);
}
