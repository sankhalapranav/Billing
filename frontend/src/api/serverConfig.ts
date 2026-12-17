import { Capacitor } from "@capacitor/core";

// The one shared cloud backend both the desktop app and the Android app
// ultimately rely on (see Dockerfile/render.yaml, and desktop_app.py's
// own copy of this same URL). Only the Android app ever uses this
// directly: its assets are bundled into the APK itself (a different
// origin from the API), so every request it makes is cross-origin and
// needs an absolute URL + its own Bearer token (see getAuthToken below)
// instead of a same-origin cookie. The desktop app never reaches this
// constant at all -- it's just a system browser window pointed directly
// at this same URL (see desktop_app.py), so the page it loads already
// *is* that origin: plain relative "/api/..." fetches and the ordinary
// session cookie work exactly the way they always did on the old local
// build, just against a remote server instead of 127.0.0.1.
//
// If this project is ever redeployed to a different Render URL, update
// this (and desktop_app.py's CLOUD_URL) and ship a new build -- there's
// no runtime configuration for it, deliberately: a single shop's own
// install has no reason to ever be asked "which server".
const CLOUD_SERVER_URL = "https://pushkar-irrigation-5cgv.onrender.com";

export function getServerBaseUrl(): string {
  return Capacitor.isNativePlatform() ? CLOUD_SERVER_URL : "";
}

const TOKEN_KEY = "pk_auth_token";

// In-memory only -- never written to localStorage or anywhere else on
// disk. This is where the live session token lives while Settings'
// "Enable Biometric Login" is on (see lib/biometricLock.ts): that
// feature moves the token OUT of plain localStorage into an Android
// Keystore-backed entry that only decrypts behind a successful
// fingerprint/face check, and a successful unlock puts the decrypted
// value here for the rest of this app session -- never back into plain
// storage. It disappears the moment this WebView process dies (app
// backgrounded long enough to be killed, force-stopped, or a fresh cold
// start), which is exactly the intended behavior: a device at rest with
// biometric lock on has no live session token sitting anywhere
// JS/disk-readable until the next successful unlock restores it here.
let inMemoryToken: string | null = null;

// getAuthToken() prefers this over plain storage so api/client.ts's own
// header-attachment keeps working unchanged regardless of which of the
// two places the token currently lives -- every call site in the app
// reads the token through this one function either way.
export function getAuthToken(): string | null {
  if (inMemoryToken) return inMemoryToken;
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

// The ordinary path: login/register/logout, and any non-biometric
// session. Always touches plain storage (the normal "stay logged in
// across app restarts" behavior every account gets by default) and
// always clears any leftover in-memory value, so a token set this way
// is never shadowed by a stale biometric-unlock value from earlier in
// the same session.
export function setAuthToken(token: string | null | undefined): void {
  inMemoryToken = null;
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* no-op */
  }
}

// The three functions below exist only for lib/biometricLock.ts's own
// enable/disable/unlock flow -- every other call site should keep using
// getAuthToken()/setAuthToken() above.

// Used right after a successful biometric unlock decrypts the token out
// of Keystore-backed storage: puts it where getAuthToken() will find it
// for the rest of this session, without ever touching plain localStorage.
export function setInMemoryAuthToken(token: string | null): void {
  inMemoryToken = token;
}

// Used when enabling biometric lock, to find the token that's about to
// be moved into secure storage (at that point it's always in plain
// storage -- the user just logged in normally, as the feature requires).
export function readPlainStoredAuthToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

// Used when enabling biometric lock, right after the token has been
// moved into secure storage -- removes the now-redundant plain copy so
// nothing readable-at-rest remains outside the Keystore-backed entry.
export function clearPlainStoredAuthToken(): void {
  try {
    localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* no-op */
  }
}

// Which business the Business Switcher last had active -- sent as the
// X-Business-Id header on every API call (see client.ts) so the backend
// knows which business's data this request is for (app/services/
// tenancy.py::get_active_business). Persisted per-device like the auth
// token, not per-account on the server, since it's just a UI
// convenience: an id this account turns out not to belong to (a stale
// value from a previous account on a shared device, or a business the
// account was since removed from) is harmless -- the backend always
// re-verifies membership and falls back to the account's own first
// business on a 403, never trusting this value alone.
const ACTIVE_BUSINESS_KEY = "pk_active_business_id";

export function getActiveBusinessId(): number | null {
  try {
    const raw = localStorage.getItem(ACTIVE_BUSINESS_KEY);
    return raw ? Number(raw) : null;
  } catch {
    return null;
  }
}

export function setActiveBusinessId(businessId: number | null | undefined): void {
  try {
    if (businessId) localStorage.setItem(ACTIVE_BUSINESS_KEY, String(businessId));
    else localStorage.removeItem(ACTIVE_BUSINESS_KEY);
  } catch {
    /* no-op */
  }
}
