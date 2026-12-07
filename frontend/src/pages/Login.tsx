import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export default function Login() {
  const { login, register, user } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  function switchMode(next: "login" | "register") {
    setMode(next);
    setError(null);
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === "login") {
        await login(username, password);
      } else {
        await register(username, name, password);
      }
      navigate("/", { replace: true });
    } catch (err: any) {
      setError(err.message || (mode === "login" ? "Login failed" : "Could not create your account"));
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
        padding: 20,
        background:
          "radial-gradient(1100px 620px at 85% -10%, rgba(13, 148, 136, 0.14), transparent 55%)," +
          "radial-gradient(900px 520px at -10% 110%, rgba(14, 165, 233, 0.12), transparent 55%)," +
          "linear-gradient(180deg, #eef4f6 0%, #e9f1f4 100%)",
      }}
    >
      <form
        onSubmit={submit}
        className="pk-card"
        style={{ width: 380, padding: "34px 32px", boxShadow: "var(--pk-shadow-lg)" }}
      >
        <div style={{ textAlign: "center", marginBottom: 20 }}>
          <svg width="52" height="52" viewBox="0 0 34 34" fill="none" style={{ margin: "0 auto 12px" }}>
            <defs>
              <linearGradient id="pk-login-grad" x1="0" y1="0" x2="34" y2="34" gradientUnits="userSpaceOnUse">
                <stop offset="0" stopColor="#2dd4bf" />
                <stop offset="1" stopColor="#0ea5e9" />
              </linearGradient>
            </defs>
            <circle cx="17" cy="17" r="17" fill="url(#pk-login-grad)" />
            <path d="M17 6.5c3.6 4.9 7 9.3 7 13.2a7 7 0 1 1-14 0c0-3.9 3.4-8.3 7-13.2Z" fill="#fff" fillOpacity="0.95" />
          </svg>
          <div style={{ fontSize: 19, fontWeight: 800, letterSpacing: "-0.015em" }}>Pushkar Irrigation</div>
          <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginTop: 4 }}>
            {mode === "login" ? "Welcome back — sign in to continue" : "Create your account to get started"}
          </div>
        </div>

        <div style={{ display: "flex", gap: 8, marginBottom: 14 }}>
          <button
            type="button"
            className={mode === "login" ? "pk-btn" : "pk-btn secondary"}
            style={{ flex: 1 }}
            onClick={() => switchMode("login")}
          >
            Sign In
          </button>
          <button
            type="button"
            className={mode === "register" ? "pk-btn" : "pk-btn secondary"}
            style={{ flex: 1 }}
            onClick={() => switchMode("register")}
          >
            Sign Up
          </button>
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
        {mode === "register" && (
          <div className="pk-field" style={{ marginTop: 10 }}>
            <label>Your Name</label>
            <input value={name} onChange={(e) => setName(e.target.value)} />
          </div>
        )}
        <div className="pk-field" style={{ marginTop: 10 }}>
          <label>Password</label>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
          {mode === "register" && (
            <span style={{ fontSize: 11, color: "var(--pk-text-muted)" }}>At least 6 characters</span>
          )}
        </div>

        <button
          className="pk-btn"
          type="submit"
          disabled={
            busy ||
            !username ||
            !password ||
            (mode === "register" && (!name || password.length < 6))
          }
          style={{ marginTop: 16, width: "100%" }}
        >
          {busy ? (mode === "login" ? "Signing in..." : "Creating account...") : mode === "login" ? "Sign in" : "Create account"}
        </button>

        {mode === "register" && (
          <div style={{ fontSize: 11, color: "var(--pk-text-muted)", marginTop: 10, textAlign: "center" }}>
            A new account created here is always a regular Operator account.
          </div>
        )}
      </form>
    </div>
  );
}
