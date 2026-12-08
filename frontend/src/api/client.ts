import { getAuthToken, getServerBaseUrl } from "./serverConfig";
import { reportNetworkFailure, reportNetworkSuccess } from "../lib/offlineStatus";

// Thrown instead of the raw fetch error on an actual network failure
// (no response arrived at all -- DNS, connection refused, timeout),
// never on an HTTP error response (a 4xx/5xx proves the server was
// reachable, so that's a real error from it, not "offline"). Callers
// that care can check `err instanceof OfflineError`; everyone else just
// sees a clear, honest message instead of a raw "Failed to fetch".
export class OfflineError extends Error {
  constructor(isWrite: boolean) {
    super(
      isWrite
        ? "You're offline. This needs an internet connection to save -- try again once you're connected."
        : "You're offline. Showing the last data saved while you were connected."
    );
    this.name = "OfflineError";
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  // Relative ("") on desktop/web: works both when the built frontend is
  // served by the backend itself on one port (desktop app / production)
  // and in `npm run dev`, where vite.config.ts proxies /api to the
  // backend on :8000. Only the Android app ever has a non-empty base URL
  // here (the cloud server's address, set on its "Connect" screen),
  // since it isn't served by that backend at all.
  const baseUrl = getServerBaseUrl();
  const token = getAuthToken();
  const headers: Record<string, string> = { "Content-Type": "application/json", ...(options.headers as any) };
  if (token) headers.Authorization = `Bearer ${token}`;

  const method = (options.method || "GET").toUpperCase();
  const isWrite = method !== "GET";

  let res: Response;
  try {
    res = await fetch(`${baseUrl}${path}`, {
      ...options,
      credentials: "include",
      headers,
    });
  } catch {
    // fetch() only ever throws for a genuine network-level failure --
    // an HTTP error status is still a normal resolved Response, handled
    // below. Reaching here means the request never got a response at
    // all, the actual definition of "offline" this app cares about.
    reportNetworkFailure();
    throw new OfflineError(isWrite);
  }
  reportNetworkSuccess();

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
  try {
    return await res.json();
  } catch {
    // A 200/OK response that isn't valid JSON only ever happens here when
    // the cloud host's own interim page (e.g. Render's "waking up" page
    // for a free-tier instance that's cold) answered instead of the real
    // app -- the actual request succeeded at the network level (no
    // OfflineError), it just hasn't reached our backend yet. keep-warm.yml
    // exists specifically to make this rare; this message is what a user
    // sees on the rare miss instead of a raw "Unexpected token '<'".
    throw new Error("The server is still starting up -- please try again in a few seconds.");
  }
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
