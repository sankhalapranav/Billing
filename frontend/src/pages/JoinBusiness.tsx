import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useBusiness } from "../business/BusinessContext";

// The self-service redemption half of a code an owner/manager generates
// on Settings -> Staff (POST .../invitations) -- reachable from
// RegisterBusiness's own screen for anyone who was handed a code rather
// than registering their own business, and from here any time after
// (an account can join more than one business this way).
export default function JoinBusiness() {
  const { user } = useAuth();
  const { switchBusiness } = useBusiness();
  const navigate = useNavigate();

  const [businessId, setBusinessId] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!user) return <Navigate to="/login" replace />;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await api.post("/api/businesses/join", { business_id: Number(businessId), code: code.trim().toUpperCase() });
      switchBusiness(Number(businessId));
    } catch (err: any) {
      setError(err.message || "Could not join that business");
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
        background: "var(--pk-bg)",
      }}
    >
      <form onSubmit={submit} className="pk-card" style={{ width: 400, padding: "34px 32px" }}>
        <div style={{ textAlign: "center", marginBottom: 20 }}>
          <div style={{ fontSize: 18, fontWeight: 650 }}>Join a business</div>
          <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginTop: 4 }}>
            Enter the business id and invite code its owner or manager shared with you.
          </div>
        </div>

        {error && (
          <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 10 }}>
            {error}
          </div>
        )}

        <div className="pk-field">
          <label>Business ID</label>
          <input value={businessId} onChange={(e) => setBusinessId(e.target.value.replace(/\D/g, ""))} autoFocus inputMode="numeric" />
        </div>
        <div className="pk-field" style={{ marginTop: 10 }}>
          <label>Invite Code</label>
          <input
            value={code}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
            style={{ fontFamily: "monospace", letterSpacing: 1 }}
          />
        </div>

        <button className="pk-btn" type="submit" disabled={busy || !businessId || !code.trim()} style={{ marginTop: 16, width: "100%" }}>
          {busy ? "Joining..." : "Join business"}
        </button>
        <button type="button" className="pk-btn secondary" style={{ marginTop: 10, width: "100%" }} onClick={() => navigate(-1)}>
          Cancel
        </button>
      </form>
    </div>
  );
}
