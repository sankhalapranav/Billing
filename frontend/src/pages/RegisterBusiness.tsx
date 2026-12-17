import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useBusiness } from "../business/BusinessContext";
import type { Business, District, Taluka, Village } from "../api/types";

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
  const [email, setEmail] = useState("");
  const [address, setAddress] = useState("");
  const [districtId, setDistrictId] = useState<number | null>(null);
  const [talukaId, setTalukaId] = useState<number | null>(null);
  const [villageId, setVillageId] = useState<number | null>(null);
  const [pinCode, setPinCode] = useState("");
  const [gstin, setGstin] = useState("");
  const [pan, setPan] = useState("");
  const [businessType, setBusinessType] = useState("");
  const [preferredLanguage, setPreferredLanguage] = useState("mr");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Business.district/taluka/village are plain display strings (not a
  // farmer's FK into the District/Taluka/Village master -- see
  // models/business.py), but the cascading select still reads from
  // that same shared master rather than a free-text field, so a shop's
  // own address is never a one-off fabricated spelling that drifts
  // from every other place this app already knows real Maharashtra
  // place names.
  const districts = useQuery({ queryKey: ["districts"], queryFn: () => api.get<District[]>("/api/locations/districts") });
  const talukas = useQuery({
    queryKey: ["talukas", districtId],
    queryFn: () => api.get<Taluka[]>(`/api/locations/talukas?district_id=${districtId}`),
    enabled: !!districtId,
  });
  const villages = useQuery({
    queryKey: ["villages", talukaId],
    queryFn: () => api.get<Village[]>(`/api/locations/villages?taluka_id=${talukaId}`),
    enabled: !!talukaId,
  });

  if (!user) return <Navigate to="/login" replace />;

  const hasExisting = businesses.length > 0;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const district = districts.data?.find((d) => d.id === districtId);
      const taluka = talukas.data?.find((t) => t.id === talukaId);
      const village = villages.data?.find((v) => v.id === villageId);
      const created = await api.post<Business>("/api/businesses", {
        name,
        owner_name: ownerName || null,
        mobile: mobile || null,
        email: email || null,
        address: address || null,
        district: district?.name_en || null,
        taluka: taluka?.name_en || null,
        village: village?.name_en || null,
        pin_code: pinCode || null,
        gstin: gstin || null,
        pan: pan || null,
        business_type: businessType || null,
        preferred_language: preferredLanguage,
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
      <form onSubmit={submit} className="pk-card" style={{ width: 520, padding: "34px 32px" }}>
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
            <label>Email</label>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
        </div>
        <div className="pk-field" style={{ marginTop: 10 }}>
          <label>Address</label>
          <input value={address} onChange={(e) => setAddress(e.target.value)} />
        </div>
        <div style={{ display: "flex", gap: 10, marginTop: 10 }}>
          <div className="pk-field" style={{ flex: 1 }}>
            <label>District</label>
            <select
              value={districtId ?? ""}
              onChange={(e) => {
                setDistrictId(e.target.value ? Number(e.target.value) : null);
                setTalukaId(null);
                setVillageId(null);
              }}
            >
              <option value="">--</option>
              {(districts.data || []).map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name_en}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field" style={{ flex: 1 }}>
            <label>Taluka</label>
            <select
              value={talukaId ?? ""}
              disabled={!districtId}
              onChange={(e) => {
                setTalukaId(e.target.value ? Number(e.target.value) : null);
                setVillageId(null);
              }}
            >
              <option value="">--</option>
              {(talukas.data || []).map((tk) => (
                <option key={tk.id} value={tk.id}>
                  {tk.name_en}
                </option>
              ))}
            </select>
          </div>
        </div>
        <div style={{ display: "flex", gap: 10, marginTop: 10 }}>
          <div className="pk-field" style={{ flex: 1 }}>
            <label>Village</label>
            <select value={villageId ?? ""} disabled={!talukaId} onChange={(e) => setVillageId(e.target.value ? Number(e.target.value) : null)}>
              <option value="">--</option>
              {(villages.data || []).map((v) => (
                <option key={v.id} value={v.id}>
                  {v.name_en}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field" style={{ flex: 1 }}>
            <label>PIN Code</label>
            <input value={pinCode} onChange={(e) => setPinCode(e.target.value)} maxLength={6} />
          </div>
        </div>
        <div style={{ display: "flex", gap: 10, marginTop: 10 }}>
          <div className="pk-field" style={{ flex: 1 }}>
            <label>GSTIN (optional)</label>
            <input value={gstin} onChange={(e) => setGstin(e.target.value)} />
          </div>
          <div className="pk-field" style={{ flex: 1 }}>
            <label>PAN (optional)</label>
            <input value={pan} onChange={(e) => setPan(e.target.value)} />
          </div>
        </div>
        <div style={{ display: "flex", gap: 10, marginTop: 10 }}>
          <div className="pk-field" style={{ flex: 1 }}>
            <label>Business Type</label>
            <select value={businessType} onChange={(e) => setBusinessType(e.target.value)}>
              <option value="">--</option>
              <option>Proprietorship</option>
              <option>Partnership</option>
              <option>Private Limited</option>
              <option>Other</option>
            </select>
          </div>
          <div className="pk-field" style={{ flex: 1 }}>
            <label>Preferred Language</label>
            <select value={preferredLanguage} onChange={(e) => setPreferredLanguage(e.target.value)}>
              <option value="mr">मराठी</option>
              <option value="en">English</option>
            </select>
          </div>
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
