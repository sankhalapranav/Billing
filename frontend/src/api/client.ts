import { getActiveBusinessId, getAuthToken, getServerBaseUrl } from "./serverConfig";
import { isOffline, reportNetworkFailure, reportNetworkSuccess } from "../lib/offlineStatus";
import { enqueueWrite } from "../lib/offlineOutbox";
import { cacheGetResponse, getCachedResponse } from "../lib/readCache";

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

// Thrown for any non-2xx HTTP response. `.message` is always a plain
// string (so every existing `catch (e) { setError(e.message) }` keeps
// working unchanged), but `.status` and `.detail` (the raw, possibly
// structured `detail` field from the JSON body) are also kept around for
// a caller that needs to react to a specific status/error code -- e.g.
// the area-mismatch 409 from PUT .../land-parcels/{id}/corners, whose
// detail carries {code, message, area_map_ha, area_712_ha, diff_ha,
// diff_pct} so the UI can build a real "confirm and save anyway" retry
// instead of parsing a sentence back apart.
export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(status: number, detail: unknown, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

// Opt-in per call site (see offlineOutbox.ts's own header comment for
// why this isn't inferred from the URL): only a write explicitly marked
// `queueOffline` is ever queued instead of failing outright when there's
// no connection. Everything else keeps today's "edit online" behaviour
// unchanged, including every endpoint this hasn't been wired up for yet.
export interface OfflineQueueOptions {
  queueOffline: true;
  // True for a POST that creates a new record -- the queued optimistic
  // response gets a negative placeholder `id` so calling code that does
  // `const f = await api.post(...); use(f.id)` keeps working against a
  // real-looking object until the real one comes back from a sync.
  isCreate?: boolean;
  // Shown in the Sync Status screen, e.g. "New farmer: Ramesh Patil".
  label: string;
}

// A record born from a queued write carries this so a page can show a
// "pending sync" badge without having to separately look the outbox up
// -- a negative `id` is the other, equally reliable signal (see
// offlineOutbox.ts's resolveLocalIds), needed for the case where this
// record's own id is real but one of its fields was just queued for
// update.
export interface PendingSyncMarker {
  _pendingSync?: true;
}

// A PUT whose body still carries the `updated_at` it was loaded with
// (true of Farmer/Quotation -- see their *Out schemas) asks the server to
// check that nothing else saved a newer edit first (app/services/
// conflict.py). Applied to the actual request path -- both the immediate
// online attempt and, since it's baked into what the outbox stores, the
// eventual offline-queued replay -- so a conflict is caught either way,
// not only when this specific save happened to be made offline.
function withExpectedUpdatedAt(path: string, method: string, body: unknown): string {
  if (method !== "PUT" || !body || typeof body !== "object") return path;
  const updatedAt = (body as Record<string, unknown>).updated_at;
  if (!updatedAt || typeof updatedAt !== "string") return path;
  const sep = path.includes("?") ? "&" : "?";
  return `${path}${sep}expected_updated_at=${encodeURIComponent(updatedAt)}`;
}

async function queueOfflineWrite<T>(
  method: "POST" | "PUT",
  path: string,
  body: unknown,
  idempotencyKey: string,
  opts: OfflineQueueOptions
): Promise<T> {
  const { localId } = await enqueueWrite({
    method,
    path,
    body,
    isCreate: opts.isCreate,
    label: opts.label,
    idempotencyKey,
    businessId: getActiveBusinessId(),
  });
  const now = new Date().toISOString();
  const optimistic: Record<string, unknown> =
    body && typeof body === "object" && !Array.isArray(body) ? { ...(body as Record<string, unknown>) } : {};
  optimistic.created_at = optimistic.created_at ?? now;
  optimistic.updated_at = now;
  optimistic._pendingSync = true;
  if (opts.isCreate) optimistic.id = localId;
  return optimistic as T;
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  rawBody?: unknown,
  queueOpts?: OfflineQueueOptions
): Promise<T> {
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
  // Which business this request acts on (app/services/tenancy.py::
  // get_active_business) -- omitted only when no business has been
  // picked yet (e.g. mid-login, before BusinessProvider loads /mine),
  // in which case the backend falls back to the account's own first
  // business, exactly as if this were an old pre-multi-business client.
  const activeBusinessId = getActiveBusinessId();
  if (activeBusinessId) headers["X-Business-Id"] = String(activeBusinessId);

  const method = (options.method || "GET").toUpperCase();
  const isWrite = method !== "GET";
  const effectivePath = queueOpts?.queueOffline ? withExpectedUpdatedAt(path, method, rawBody) : path;

  // Generated before the very first attempt, not only when actually
  // queuing: if this "online" attempt times out or drops after the
  // server already committed it but before the response arrived, the
  // eventual offline-outbox replay reuses this same key, so the server
  // recognises it as the same write (see app/main.py's idempotency_guard)
  // instead of applying it twice.
  let idempotencyKey: string | undefined;
  if (isWrite && queueOpts?.queueOffline) {
    idempotencyKey = crypto.randomUUID();
    headers["Idempotency-Key"] = idempotencyKey;
  }

  if (isWrite && queueOpts?.queueOffline && isOffline()) {
    return queueOfflineWrite<T>(method as "POST" | "PUT", effectivePath, rawBody, idempotencyKey!, queueOpts);
  }

  let res: Response;
  try {
    res = await fetch(`${baseUrl}${effectivePath}`, {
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
    if (isWrite && queueOpts?.queueOffline) {
      return queueOfflineWrite<T>(method as "POST" | "PUT", effectivePath, rawBody, idempotencyKey!, queueOpts);
    }
    if (!isWrite) {
      // The durable local read-cache (lib/readCache.ts) -- every GET
      // this business has successfully fetched before gets written
      // there on the way out below; this is what makes "view offline"
      // work for a page that was never specifically wired for it.
      const cached = await getCachedResponse<T>(activeBusinessId, path);
      if (cached !== undefined) return cached;
    }
    throw new OfflineError(isWrite);
  }
  reportNetworkSuccess();

  if (res.status === 401 && !path.startsWith("/api/auth/")) {
    // Session missing/expired mid-use -- let AuthProvider redirect to
    // /login rather than every caller having to special-case this.
    window.dispatchEvent(new CustomEvent("auth:unauthorized"));
  }
  if (!res.ok) {
    // A 409's detail can be an object ({message, current} -- app/services/
    // conflict.py; or {code, message, ...} -- e.g. land_parcels.py's
    // area_mismatch_confirmation_required) instead of a plain string like
    // every other error response. `rawDetail` keeps that whole object
    // around (as `ApiError.detail`) so a caller that needs the extra
    // fields (e.g. to build a "confirm and save anyway" retry) can read
    // them, while `.message` stays a plain string for every existing
    // catch block that only ever read that.
    let rawDetail: unknown = res.statusText;
    try {
      const body = await res.json();
      if (body.detail !== undefined) rawDetail = body.detail;
    } catch {
      /* non-JSON error body */
    }
    const message =
      (typeof rawDetail === "object" && rawDetail ? (rawDetail as any).message : rawDetail) || res.statusText;
    throw new ApiError(res.status, rawDetail, message);
  }
  if (res.status === 204) return undefined as T;
  try {
    const parsed = await res.json();
    if (!isWrite) void cacheGetResponse(activeBusinessId, path, parsed);
    return parsed;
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
  post: <T>(path: string, body?: unknown, queueOpts?: OfflineQueueOptions) =>
    request<T>(path, { method: "POST", body: body ? JSON.stringify(body) : undefined }, body, queueOpts),
  put: <T>(path: string, body?: unknown, queueOpts?: OfflineQueueOptions) =>
    request<T>(path, { method: "PUT", body: body ? JSON.stringify(body) : undefined }, body, queueOpts),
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
    const businessId = getActiveBusinessId();
    let url = `${base}${path}`;
    const params: string[] = [];
    if (token) params.push(`token=${encodeURIComponent(token)}`);
    // Same reasoning as the token param just above: a plain top-level
    // navigation can't carry the X-Business-Id header client.ts sends on
    // every fetch() call, so this is the one other path in from
    // app/services/tenancy.py::get_active_business for it.
    if (businessId) params.push(`business_id=${encodeURIComponent(String(businessId))}`);
    if (params.length) {
      const sep = url.includes("?") ? "&" : "?";
      url += sep + params.join("&");
    }
    return url;
  },
};
