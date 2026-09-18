import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export default function Login() {
  const { login, user } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await login(username, password);
      navigate("/", { replace: true });
    } catch (err: any) {
      setError(err.message || "Login failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        background: "linear-gradient(180deg, #eef4f6 0%, #e9f1f4 100%)",
      }}
    >
      <form onSubmit={submit} className="pk-card" style={{ width: 340 }}>
        <div style={{ textAlign: "center", marginBottom: 14 }}>
          <svg width="44" height="44" viewBox="0 0 34 34" fill="none" style={{ margin: "0 auto 8px" }}>
            <defs>
              <linearGradient id="pk-login-grad" x1="0" y1="0" x2="34" y2="34" gradientUnits="userSpaceOnUse">
                <stop offset="0" stopColor="#2dd4bf" />
                <stop offset="1" stopColor="#0ea5e9" />
              </linearGradient>
            </defs>
            <circle cx="17" cy="17" r="17" fill="url(#pk-login-grad)" />
            <path d="M17 6.5c3.6 4.9 7 9.3 7 13.2a7 7 0 1 1-14 0c0-3.9 3.4-8.3 7-13.2Z" fill="#fff" fillOpacity="0.95" />
          </svg>
          <div className="pk-card-title" style={{ margin: 0 }}>
            Pushkar Irrigation
          </div>
          <div style={{ fontSize: 12, color: "var(--pk-text-muted)" }}>Sign in to continue</div>
        </div>
        {error && (
          <div className="pk-checklist-item" style={{ background: "#fdeaea", color: "#a83a3a", marginBottom: 10 }}>
            {error}
          </div>
        )}
        <div className="pk-field">
          <label>Username</label>
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoFocus />
        </div>
        <div className="pk-field" style={{ marginTop: 10 }}>
          <label>Password</label>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </div>
        <button className="pk-btn" type="submit" disabled={busy || !username || !password} style={{ marginTop: 16, width: "100%" }}>
          {busy ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </div>
  );
}
