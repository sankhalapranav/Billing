import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { cacheBusted } from "../lib/imageCache";
import { useBusiness } from "../business/BusinessContext";
import { hasCapability } from "../business/permissions";

type CompanySettings = {
  shop_name: string;
  proprietor_name?: string | null;
  address?: string | null;
  mobile?: string | null;
  email?: string | null;
  gstin?: string | null;
  hsn_code?: string | null;
  jurisdiction?: string | null;
  logo_path?: string | null;
};

// A focused subset of Settings.tsx's own "Your Shop" card -- same
// model, same /api/settings endpoints (reused, not duplicated) -- for
// the branding brief's "Company Profile" dropdown destination. Settings
// itself is untouched; this just gives the identity fields their own
// quick, dedicated screen reachable from the header.
export default function CompanyProfile() {
  const { activeBusiness } = useBusiness();
  const canEdit = hasCapability(activeBusiness?.role, "manage_settings");
  const queryClient = useQueryClient();
  const [settings, setSettings] = useState<CompanySettings | null>(null);
  const [logoBusy, setLogoBusy] = useState(false);
  const [logoCacheBust, setLogoCacheBust] = useState(0);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ text: string; ok: boolean } | null>(null);

  useEffect(() => {
    api.get<CompanySettings>("/api/settings").then(setSettings);
  }, []);

  async function save() {
    if (!settings) return;
    setSaving(true);
    setMessage(null);
    try {
      const saved = await api.put<CompanySettings>("/api/settings", settings);
      setSettings(saved);
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      setMessage({ text: "Company profile saved.", ok: true });
    } catch (e: any) {
      setMessage({ text: e.message || "Could not save.", ok: false });
    } finally {
      setSaving(false);
    }
  }

  async function uploadLogo(file: File) {
    setLogoBusy(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const resp = await fetch(api.printUrl("/api/settings/logo"), { method: "POST", body: form, credentials: "include" });
      if (resp.ok) {
        setSettings(await resp.json());
        setLogoCacheBust((n) => n + 1);
        queryClient.invalidateQueries({ queryKey: ["settings"] });
      } else {
        const body = await resp.json().catch(() => null);
        setMessage({ text: body?.detail || "Could not upload logo.", ok: false });
      }
    } finally {
      setLogoBusy(false);
    }
  }

  async function removeLogo() {
    setLogoBusy(true);
    try {
      const saved = await api.delete<CompanySettings>("/api/settings/logo");
      setSettings(saved);
      setLogoCacheBust((n) => n + 1);
      queryClient.invalidateQueries({ queryKey: ["settings"] });
    } finally {
      setLogoBusy(false);
    }
  }

  if (!settings) return <div className="pk-card">Loading...</div>;

  return (
    <div>
      <div className="pk-card">
        <div className="pk-card-title">Company Profile</div>
        {!canEdit && (
          <p style={{ fontSize: 12, color: "var(--pk-text-muted)", marginTop: -6 }}>
            Read-only -- only an owner/admin with "Manage Settings" can edit these.
          </p>
        )}
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>Company / Shop Name</label>
            <input
              value={settings.shop_name}
              disabled={!canEdit}
              onChange={(e) => setSettings({ ...settings, shop_name: e.target.value })}
            />
          </div>
          <div className="pk-field">
            <label>Proprietor Name</label>
            <input
              value={settings.proprietor_name || ""}
              disabled={!canEdit}
              onChange={(e) => setSettings({ ...settings, proprietor_name: e.target.value })}
            />
          </div>
          <div className="pk-field">
            <label>Mobile Number</label>
            <input
              value={settings.mobile || ""}
              disabled={!canEdit}
              onChange={(e) => setSettings({ ...settings, mobile: e.target.value })}
            />
          </div>
          <div className="pk-field">
            <label>Email</label>
            <input
              type="email"
              value={settings.email || ""}
              disabled={!canEdit}
              onChange={(e) => setSettings({ ...settings, email: e.target.value })}
            />
          </div>
          <div className="pk-field">
            <label>Address</label>
            <input
              value={settings.address || ""}
              disabled={!canEdit}
              onChange={(e) => setSettings({ ...settings, address: e.target.value })}
            />
          </div>
          <div className="pk-field">
            <label>GSTIN</label>
            <input
              value={settings.gstin || ""}
              disabled={!canEdit}
              onChange={(e) => setSettings({ ...settings, gstin: e.target.value })}
            />
          </div>
        </div>

        <div style={{ marginTop: 14 }}>
          <label style={{ display: "block", fontSize: 12.5, fontWeight: 600, marginBottom: 6 }}>Company Logo</label>
          <p style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: 0, marginBottom: 10 }}>
            Shown beside the company name in the header and printed on Quotation/Tax Invoice/Delivery Challan headers.
          </p>
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            {settings.logo_path && (
              <img
                src={cacheBusted(api.printUrl("/api/settings/logo"), logoCacheBust)}
                alt="Company logo"
                style={{
                  height: 56,
                  maxWidth: 140,
                  objectFit: "contain",
                  border: "1px solid var(--pk-border)",
                  borderRadius: 4,
                  padding: 4,
                }}
              />
            )}
            {canEdit && (
              <>
                <input
                  type="file"
                  accept=".png,.jpg,.jpeg,.svg"
                  disabled={logoBusy}
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) uploadLogo(file);
                    e.target.value = "";
                  }}
                />
                {settings.logo_path && (
                  <button className="pk-btn secondary" type="button" onClick={removeLogo} disabled={logoBusy}>
                    Remove
                  </button>
                )}
              </>
            )}
          </div>
        </div>

        {message && (
          <p style={{ fontSize: 12.5, color: message.ok ? "var(--pk-success)" : "var(--pk-danger)", marginTop: 14, marginBottom: 0 }}>
            {message.text}
          </p>
        )}

        {canEdit && (
          <button className="pk-btn" type="button" onClick={save} disabled={saving} style={{ marginTop: 14 }}>
            {saving ? "Saving..." : "Save"}
          </button>
        )}
      </div>
    </div>
  );
}
