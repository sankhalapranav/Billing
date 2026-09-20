import { createContext, useContext, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { api } from "../api/client";

export type AuthUser = { id: number; username: string; name: string; role: string; has_default_password?: boolean };

type AuthState = {
  user: AuthUser | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (username: string, name: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  async function refresh() {
    try {
      const me = await api.get<AuthUser>("/api/auth/me");
      setUser(me);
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
    setUser(me);
  }

  async function register(username: string, name: string, password: string) {
    // Always an "operator" account -- the request body has no role field
    // to grant anything else, and the backend ignores one even if sent.
    const me = await api.post<AuthUser>("/api/auth/register", { username, name, password });
    setUser(me);
  }

  async function logout() {
    await api.post("/api/auth/logout");
    setUser(null);
  }

  return <AuthContext.Provider value={{ user, loading, login, register, logout, refresh }}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return <div style={{ padding: 60, textAlign: "center", color: "var(--pk-text-muted)" }}>Loading…</div>;
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}
