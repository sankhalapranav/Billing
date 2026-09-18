import { useEffect, useState } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";

export default function Settings() {
  const { user } = useAuth();
  const [settings, setSettings] = useState<any>(null);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [passwordMessage, setPasswordMessage] = useState<{ text: string; ok: boolean } | null>(null);
  const [changingPassword, setChangingPassword] = useState(false);

  async function changePassword() {
    setPasswordMessage(null);
    setChangingPassword(true);
    try {
      await api.put("/api/auth/change-password", { current_password: currentPassword, new_password: newPassword });
      setCurrentPassword("");
      setNewPassword("");
      setPasswordMessage({ text: "Password updated.", ok: true });
    } catch (e: any) {
      setPasswordMessage({ text: e.message || "Could not change password.", ok: false });
    } finally {
      setChangingPassword(false);
    }
  }

  useEffect(() => {
    api.get("/api/settings").then(setSettings);
  }, []);

  async function save() {
    const saved = await api.put("/api/settings", settings);
    setSettings(saved);
  }

  if (!settings) return <div>Loading...</div>;

  return (
    <div>
      <div className="pk-card">
        <div className="pk-card-title">Your Shop</div>
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>Shop Name</label>
            <input value={settings.shop_name} onChange={(e) => setSettings({ ...settings, shop_name: e.target.value })} />
          </div>
          <div className="pk-field">
            <label>Mobile Number</label>
            <input value={settings.mobile || ""} onChange={(e) => setSettings({ ...settings, mobile: e.target.value })} />
          </div>
          <div className="pk-field">
            <label>Address</label>
            <input value={settings.address || ""} onChange={(e) => setSettings({ ...settings, address: e.target.value })} />
          </div>
          <div className="pk-field">
            <label>GSTIN</label>
            <input value={settings.gstin || ""} onChange={(e) => setSettings({ ...settings, gstin: e.target.value })} />
          </div>
        </div>
      </div>

      <div className="pk-card">
        <div className="pk-card-title">Billing Defaults</div>
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>CGST %</label>
            <input
              type="number"
              value={settings.default_cgst_pct}
              onChange={(e) => setSettings({ ...settings, default_cgst_pct: Number(e.target.value) })}
            />
          </div>
          <div className="pk-field">
            <label>SGST %</label>
            <input
              type="number"
              value={settings.default_sgst_pct}
              onChange={(e) => setSettings({ ...settings, default_sgst_pct: Number(e.target.value) })}
            />
          </div>
          <div className="pk-field">
            <label>Invoice Prefix</label>
            <input value={settings.invoice_prefix} onChange={(e) => setSettings({ ...settings, invoice_prefix: e.target.value })} />
          </div>
        </div>
      </div>

      <button className="pk-btn" onClick={save}>
        Save
      </button>

      <div className="pk-card">
        <div className="pk-card-title">Account</div>
        <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginBottom: 10 }}>
          Signed in as <b>{user?.username}</b>. Change the starter password here the first time you sign in — it's a
          placeholder, not a real credential.
        </div>
        {passwordMessage && (
          <div
            className="pk-checklist-item"
            style={
              passwordMessage.ok
                ? { background: "var(--pk-teal-light)", color: "var(--pk-teal-dark)" }
                : { background: "#fdeaea", color: "#a83a3a" }
            }
          >
            {passwordMessage.text}
          </div>
        )}
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>Current Password</label>
            <input type="password" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>New Password</label>
            <input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
          </div>
        </div>
        <button
          className="pk-btn secondary"
          type="button"
          onClick={changePassword}
          disabled={!currentPassword || newPassword.length < 6 || changingPassword}
          style={{ marginTop: 10 }}
        >
          {changingPassword ? "Saving..." : "Change password"}
        </button>
      </div>
    </div>
  );
}
