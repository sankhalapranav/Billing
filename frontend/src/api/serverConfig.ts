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
