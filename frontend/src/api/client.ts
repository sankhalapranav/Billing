import { getAuthToken, getServerBaseUrl } from "./serverConfig";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  // Relative ("") on desktop/web: works both when the built frontend is
  // served by the backend itself on one port (desktop app / production)
  // and in `npm run dev`, where vite.config.ts proxies /api to the
  // backend on :8000. Only the Android app ever has a non-empty base URL
  // here (the shop PC's address, set on its "Connect to your shop PC"
  // screen), since it isn't served by that backend at all.
  const baseUrl = getServerBaseUrl();
  const token = getAuthToken();
  const headers: Record<string, string> = { "Content-Type": "application/json", ...(options.headers as any) };
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${baseUrl}${path}`, {
    ...options,
    credentials: "include",
    headers,
  });
  if (res.status === 401 && !path.startsWith("/api/auth/")) {
    // Session missing/expired mid-use -- let AuthProvider redirect to
    // /login rather than every caller having to special-case this.
    window.dispatchEvent(new CustomEvent("auth:unauthorized"));
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body: body ? JSON.stringify(body) : undefined }),
  put: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "PUT", body: body ? JSON.stringify(body) : undefined }),
  delete: <T>(path: string) => request<T>(path, { method: "DELETE" }),
  printUrl: (path: string) => {
    // Every call site opens this in a new tab/window (window.open), a
    // plain top-level navigation that can't carry a custom Authorization
    // header the way a fetch() call can -- fine on desktop, where the
    // browser just sends the same-origin session cookie automatically,
    // but the Android app has no cookie at all (see serverConfig.ts).
    // Appending the token as a query param (accepted as a third fallback
    // by app/main.py's require_session, after the cookie and the header)
    // is the standard way to authenticate a plain link/navigation like
    // this one.
    const base = getServerBaseUrl();
    const token = getAuthToken();
    if (!token) return `${base}${path}`;
    const sep = path.includes("?") ? "&" : "?";
    return `${base}${path}${sep}token=${encodeURIComponent(token)}`;
  },
};
