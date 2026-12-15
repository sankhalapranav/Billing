import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useBusiness } from "../business/BusinessContext";
import type { Business } from "../api/types";

// Reached two ways: automatically (RequireBusiness redirects here for an
// account with zero businesses -- a brand new self-registered account,
// since POST /api/auth/register never creates one) or by choice (the
// Business Switcher's own "+ Register another business" link, for an
// owner who already has one and wants a second, fully separate one --
// see app/routers/businesses.py::register_business's own "never copies
// another business's values" rule, which this form respects by starting
// every field blank rather than pre-filling from the current business).
export default function RegisterBusiness() {
  const { user } = useAuth();
  const { businesses, loading, switchBusiness } = useBusiness();
  const navigate = useNavigate();

  const [name, setName] = useState("");
  const [ownerName, setOwnerName] = useState("");
  const [mobile, setMobile] = useState("");
  const [address, setAddress] = useState("");
  const [gstin, setGstin] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!user) return <Navigate to="/login" replace />;

  const hasExisting = businesses.length > 0;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const created = await api.post<Business>("/api/businesses", {
        name,
        owner_name: ownerName || null,
        mobile: mobile || null,
        address: address || null,
        gstin: gstin || null,
      });
      // Jumps straight into the new business (a full reload, same as any
      // other business switch -- see BusinessContext.tsx's own reasoning
      // for why that's the safe way to drop every page's stale cache).
      switchBusiness(created.id);
    } catch (err: any) {
      setError(err.message || "Could not register the business");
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
      <form onSubmit={submit} className="pk-card" style={{ width: 440, padding: "34px 32px" }}>
        <div style={{ textAlign: "center", marginBottom: 20 }}>
          <svg width="48" height="48" viewBox="0 0 34 34" fill="none" style={{ margin: "0 auto 12px" }}>
            <circle cx="17" cy="17" r="17" fill="var(--pk-teal)" />
            <path d="M17 6.5c3.6 4.9 7 9.3 7 13.2a7 7 0 1 1-14 0c0-3.9 3.4-8.3 7-13.2Z" fill="#fff" fillOpacity="0.95" />
          </svg>
          <div style={{ fontSize: 18, fontWeight: 650 }}>
            {hasExisting ? "Register another business" : "Register your business"}
          </div>
          <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginTop: 4 }}>
            {hasExisting
              ? "A brand new, fully separate business -- its own farmers, stock, and bills, never shared with your other one."
              : "One last step before you can start -- every farmer, bill and scheme file belongs to a business, not just your account."}
          </div>
        </div>

        {error && (
          <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 10 }}>
            {error}
          </div>
        )}

        <div className="pk-field">
          <label>Business Name *</label>
          <input value={name} onChange={(e) => setName(e.target.value)} autoFocus />
        </div>
        <div className="pk-field" style={{ marginTop: 10 }}>
          <label>Owner Name</label>
          <input value={ownerName} onChange={(e) => setOwnerName(e.target.value)} />
        </div>
        <div style={{ display: "flex", gap: 10, marginTop: 10 }}>
          <div className="pk-field" style={{ flex: 1 }}>
            <label>Mobile</label>
            <input value={mobile} onChange={(e) => setMobile(e.target.value)} />
          </div>
          <div className="pk-field" style={{ flex: 1 }}>
            <label>GSTIN</label>
            <input value={gstin} onChange={(e) => setGstin(e.target.value)} />
          </div>
        </div>
        <div className="pk-field" style={{ marginTop: 10 }}>
          <label>Address</label>
          <input value={address} onChange={(e) => setAddress(e.target.value)} />
        </div>

        <button className="pk-btn" type="submit" disabled={busy || !name.trim()} style={{ marginTop: 16, width: "100%" }}>
          {busy ? "Registering..." : "Register business"}
        </button>

        {!hasExisting && !loading && (
          <div style={{ marginTop: 14, textAlign: "center", fontSize: 12.5, color: "var(--pk-text-muted)" }}>
            Were you invited to an existing business instead?{" "}
            <button
              type="button"
              onClick={() => navigate("/join-business")}
              style={{ background: "none", border: "none", padding: 0, color: "var(--pk-teal)", cursor: "pointer", font: "inherit" }}
            >
              Join with a code
            </button>
          </div>
        )}

        {hasExisting && !loading && (
          <button
            type="button"
            className="pk-btn secondary"
            style={{ marginTop: 10, width: "100%" }}
            onClick={() => navigate("/")}
          >
            Cancel
          </button>
        )}
      </form>
    </div>
  );
}
