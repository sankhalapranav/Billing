import { createContext, useContext, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { api } from "../api/client";
import { setAuthToken } from "../api/serverConfig";
import { clearAllCachedQueryData } from "../lib/queryClient";
import { isBiometricLockEnabled } from "../lib/biometricLock";
import { BiometricLockScreen } from "../layout/BiometricLockScreen";

export type AuthUser = {
  id: number;
  username: string;
  name: string;
  role: string;
  photo_path?: string | null;
  has_default_password?: boolean;
  // App-wide, cross-business reviewer for the manufacturer-request queue
  // (/manufacturer-requests) -- never set via any API, purely informs
  // whether that screen/nav entry should show at all; the real
  // enforcement is server-side (app/services/permissions.py::
  // require_superadmin).
  is_superadmin?: boolean;
  // Only ever present on the login/register response, not on plain
  // /auth/me -- see app/schemas.py's MeOut.
  token?: string | null;
};

type AuthState = {
  user: AuthUser | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (username: string, name: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  // Bumped on every refresh() -- the header avatar and My Profile's own
  // preview are two separate <img> elements with the same src, so
  // neither notices a just-uploaded/removed photo (same URL, browser
  // keeps showing what it already rendered) without this in the query
  // string to force it to actually re-fetch.
  photoVersion: number;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [photoVersion, setPhotoVersion] = useState(0);

  async function refresh() {
    try {
      const me = await api.get<AuthUser>("/api/auth/me");
      setUser(me);
      setPhotoVersion((v) => v + 1);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
    // Any 401 from any API call (session expired mid-use) drops back to
    // the login screen, without every page having to handle it itself.
    const onUnauthorized = () => setUser(null);
    window.addEventListener("auth:unauthorized", onUnauthorized);
    return () => window.removeEventListener("auth:unauthorized", onUnauthorized);
  }, []);

  async function login(username: string, password: string) {
    const me = await api.post<AuthUser>("/api/auth/login", { username, password });
    // No-op on desktop/web (me.token is always undefined there -- the
    // browser's own cookie is already doing the job); on the Android app
    // this is the only place that ever learns the session token at all.
    setAuthToken(me.token);
    // A shared/shop device can have had a DIFFERENT account signed in
    // before this login (killed the app instead of tapping Logout, a
    // token that silently expired, a demo unit someone handed off) --
    // without this, that other account's own cached farmers/quotations/
    // stock (react-query's cache carries no account or business id of
    // its own) would render for this account too, for however long it
    // takes this page's real queries to overwrite them. Cleared BEFORE
    // setUser so no query can mount against the old cache under the new
    // identity even for one render.
    clearAllCachedQueryData();
    setUser(me);
  }

  async function register(username: string, name: string, password: string) {
    // Always an "operator" account -- the request body has no role field
    // to grant anything else, and the backend ignores one even if sent.
    const me = await api.post<AuthUser>("/api/auth/register", { username, name, password });
    setAuthToken(me.token);
    // Same reasoning as login() above -- a brand NEW account is exactly
    // as exposed to a previous account's stale cached data on a shared
    // device as an existing one logging back in is; "new user signing up
    // can see another shop's quotations" was traced to this call site
    // being the one missing this clear.
    clearAllCachedQueryData();
    setUser(me);
  }

  async function logout() {
    await api.post("/api/auth/logout");
    setAuthToken(null);
    setUser(null);
    // A shared/shop computer can have a different person log in right
    // after -- without this, the persisted offline cache (App.tsx) would
    // keep showing the previous account's farmers/quotations/stock for a
    // moment, or until every query's own staleTime happened to elapse.
    clearAllCachedQueryData();
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refresh, photoVersion }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

function InitialLoadingScreen() {
  // Plain "Loading..." forever with no explanation reads as the app
  // being stuck, especially on the one request in a while that catches
  // the cloud backend's free-tier instance cold (see
  // .github/workflows/keep-warm.yml, which exists specifically to make
  // that rare in practice) -- after a few seconds this swaps to a
  // message that at least says why, instead of leaving it a mystery.
  const [showSlowMessage, setShowSlowMessage] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setShowSlowMessage(true), 4000);
    return () => clearTimeout(timer);
  }, []);

  return (
    <div style={{ padding: 60, textAlign: "center", color: "var(--pk-text-muted)" }}>
      <div
        style={{
          width: 28,
          height: 28,
          margin: "0 auto 14px",
          border: "3px solid var(--pk-border)",
          borderTopColor: "var(--pk-teal)",
          borderRadius: "50%",
          animation: "pk-spin 0.8s linear infinite",
        }}
      />
      {showSlowMessage ? (
        <div style={{ fontSize: 13 }}>
          Still connecting ... this can take a little longer the first time today.
        </div>
      ) : (
        <div style={{ fontSize: 13 }}>Loading…</div>
      )}
    </div>
  );
}

export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  // Re-checked, not just read once, on every mount of this component --
  // which happens exactly once per real app launch for this route's own
  // shared layout (see App.tsx), so this prompts once per cold start,
  // not on every page navigation underneath it; logging out and back in
  // remounts it too, which is a reasonable point to re-lock as well.
  const [unlocked, setUnlocked] = useState(() => !isBiometricLockEnabled());

  if (loading) {
    return <InitialLoadingScreen />;
  }
  if (!user) return <Navigate to="/login" replace />;
  if (!unlocked) return <BiometricLockScreen onUnlocked={() => setUnlocked(true)} />;
  return <>{children}</>;
}
