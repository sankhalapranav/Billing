// Only ever set on the Android app (Capacitor) build -- the desktop/web
// build leaves both of these unset forever and keeps using relative
// "/api/..." URLs + the browser's own session cookie, exactly as before
// this file existed.
//
// The Android app isn't served by the same FastAPI process that answers
// its API calls (its assets are bundled into the APK itself -- see
// capacitor.config.ts), so every request it makes is cross-origin, to
// whatever address the shop PC is reachable at on the shop's WiFi
// (entered once on the "Connect to your shop PC" screen). It carries its
// own session token as an Authorization header instead of relying on a
// cross-origin cookie, which a plain-HTTP LAN connection can't use
// reliably anyway (SameSite=None, the only mode that survives cross-site,
// requires HTTPS).
const BASE_URL_KEY = "pk_server_base_url";
const TOKEN_KEY = "pk_auth_token";

export function getServerBaseUrl(): string {
  try {
    return localStorage.getItem(BASE_URL_KEY) || "";
  } catch {
    return "";
  }
}

export function setServerBaseUrl(url: string): void {
  try {
    // Strip any trailing slash so `${base}${path}` never doubles one up.
    localStorage.setItem(BASE_URL_KEY, url.replace(/\/+$/, ""));
  } catch {
    /* private window / blocked storage -- the setup screen will just ask again next launch */
  }
}

export function clearServerBaseUrl(): void {
  try {
    localStorage.removeItem(BASE_URL_KEY);
  } catch {
    /* no-op */
  }
}

export function getAuthToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string | null | undefined): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* no-op */
  }
}
