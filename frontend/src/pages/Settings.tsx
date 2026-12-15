import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import type { AppUser } from "../api/types";
import {
  isNativeAndroid,
  isBiometricSupported,
  isBiometricLockEnabled,
  setBiometricLockEnabled,
  verifyBiometric,
} from "../lib/biometricLock";

export default function Settings() {
  const { user, refresh } = useAuth();
  const queryClient = useQueryClient();
  const [settings, setSettings] = useState<any>(null);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [passwordMessage, setPasswordMessage] = useState<{ text: string; ok: boolean } | null>(null);
  const [changingPassword, setChangingPassword] = useState(false);
  const [logoBusy, setLogoBusy] = useState(false);
  const [logoCacheBust, setLogoCacheBust] = useState(0);
  const [biometricSupported, setBiometricSupported] = useState(false);
  const [biometricEnabled, setBiometricEnabled] = useState(isBiometricLockEnabled());
  const [biometricBusy, setBiometricBusy] = useState(false);
  const [biometricMessage, setBiometricMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!isNativeAndroid()) return;
    isBiometricSupported().then(setBiometricSupported);
  }, []);

  async function toggleBiometric() {
    setBiometricMessage(null);
    if (biometricEnabled) {
      // Turning it off never needs a fingerprint check -- only turning it
      // on (below) does, so a lost/changed fingerprint can't trap someone.
      setBiometricLockEnabled(false);
      setBiometricEnabled(false);
      return;
    }
    setBiometricBusy(true);
    try {
      const outcome = await verifyBiometric("Confirm your fingerprint or face to turn this on");
      if (outcome === "success") {
        setBiometricLockEnabled(true);
        setBiometricEnabled(true);
      } else if (outcome === "unavailable") {
        setBiometricMessage("No fingerprint or face is set up on this phone yet. Add one in your phone's settings first.");
      } else {
        setBiometricMessage("That didn't go through -- try again.");
      }
    } finally {
      setBiometricBusy(false);
    }
  }

  async function changePassword() {
    setPasswordMessage(null);
    setChangingPassword(true);
    try {
      await api.put("/api/auth/change-password", { current_password: currentPassword, new_password: newPassword });
      setCurrentPassword("");
      setNewPassword("");
      setPasswordMessage({ text: "Password updated.", ok: true });
      // The setup banner's "still using the starter password" nudge reads
      // AuthContext's own cached user, not a live fetch -- without this it
      // wouldn't notice the change until some unrelated remount happened.
      await refresh();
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
    // The setup banner (layout/SetupBanner.tsx) has its own cached fetch
    // of the same endpoint -- without this it wouldn't notice a just-
    // saved shop_name until some unrelated refetch happened to occur.
    queryClient.invalidateQueries({ queryKey: ["settings"] });
  }

  async function uploadLogo(file: File) {
    setLogoBusy(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const resp = await fetch("/api/settings/logo", { method: "POST", body: form, credentials: "include" });
      if (resp.ok) {
        setSettings(await resp.json());
        setLogoCacheBust((n) => n + 1);
      }
    } finally {
      setLogoBusy(false);
    }
  }

  async function removeLogo() {
    setLogoBusy(true);
    try {
      const saved = await api.delete<any>("/api/settings/logo");
      setSettings(saved);
      setLogoCacheBust((n) => n + 1);
    } finally {
      setLogoBusy(false);
    }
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
          <div className="pk-field">
            <label>HSN No.</label>
            <input
              value={settings.hsn_code || ""}
              onChange={(e) => setSettings({ ...settings, hsn_code: e.target.value })}
              placeholder="e.g. 8424"
            />
          </div>
          <div className="pk-field">
            <label>Jurisdiction</label>
            <input
              value={settings.jurisdiction || ""}
              onChange={(e) => setSettings({ ...settings, jurisdiction: e.target.value })}
              placeholder="e.g. JAMNER"
            />
          </div>
        </div>
        <p style={{ fontSize: 11, color: "var(--pk-text-muted)", marginTop: 8, marginBottom: 0 }}>
          HSN No. and Jurisdiction print on every Quotation/Tax Invoice header when filled in -- leave either blank
          to leave it off the printed paper entirely.
        </p>

        <div style={{ marginTop: 14 }}>
          <label style={{ display: "block", fontSize: 12.5, fontWeight: 600, marginBottom: 6 }}>Shop Logo</label>
          <p style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: 0, marginBottom: 10 }}>
            Printed on every Quotation, Tax Invoice and Delivery Challan, alongside your shop name and GSTIN.
          </p>
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            {settings.logo_path && (
              <img
                src={`/api/settings/logo?v=${logoCacheBust}`}
                alt="Shop logo"
                style={{ height: 56, maxWidth: 140, objectFit: "contain", border: "1px solid var(--pk-border)", borderRadius: 4, padding: 4 }}
              />
            )}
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
          </div>
        </div>
      </div>

      <div className="pk-card">
        <div className="pk-card-title">Phone App</div>
        <p style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginTop: -4, marginBottom: 0 }}>
          Install the Pushkar Irrigation Android app on your phone and sign in with the same username and
          password you use here. No setup or WiFi connection needed -- farmers, quotations, invoices and stock
          are shared automatically between this computer and the phone.
        </p>
        {biometricSupported && (
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginTop: 14 }}>
            <input
              type="checkbox"
              id="biometric-lock-toggle"
              checked={biometricEnabled}
              disabled={biometricBusy}
              onChange={toggleBiometric}
            />
            <label htmlFor="biometric-lock-toggle" style={{ fontSize: 13 }}>
              Unlock with fingerprint / face
            </label>
          </div>
        )}
        {biometricSupported && (
          <p style={{ fontSize: 12, color: "var(--pk-text-muted)", marginTop: 4, marginBottom: 0 }}>
            When on, opening the app on this phone asks for your fingerprint or face before showing any data.
            Your sign-in itself doesn't change -- if the check ever fails, you can still use your password.
          </p>
        )}
        {biometricMessage && (
          <p style={{ fontSize: 12, color: "var(--pk-red, #c0392b)", marginTop: 6, marginBottom: 0 }}>
            {biometricMessage}
          </p>
        )}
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
            <label>Tax Invoice Prefix</label>
            <input value={settings.invoice_prefix} onChange={(e) => setSettings({ ...settings, invoice_prefix: e.target.value })} />
          </div>
          <div className="pk-field">
            <label>Quotation Prefix</label>
            <input
              value={settings.quotation_prefix}
              onChange={(e) => setSettings({ ...settings, quotation_prefix: e.target.value })}
            />
          </div>
          <div className="pk-field">
            <label>Delivery Challan Prefix</label>
            <input
              value={settings.delivery_challan_prefix}
              onChange={(e) => setSettings({ ...settings, delivery_challan_prefix: e.target.value })}
            />
          </div>
          <div className="pk-field">
            <label>Cash Bill Prefix</label>
            <input
              value={settings.cash_sale_prefix}
              onChange={(e) => setSettings({ ...settings, cash_sale_prefix: e.target.value })}
            />
          </div>
        </div>
        <p style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: 8 }}>
          Each prints as its own series, e.g. a Quotation Prefix of "QUO" numbers quotations QUO/2026-27/0001,
          independently of the Tax Invoice, Delivery Challan and Cash Bill series.
        </p>
      </div>

      <div className="pk-card">
        <div className="pk-card-title">Survey Number Lookup (optional)</div>
        <p style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: -6, marginBottom: 10 }}>
          Lets the Farmer Filing wizard's "Fetch from Survey No." button auto-fill a plot's 4 corners from an
          external land-records lookup, instead of tapping them on the map. Off by default -- manual map-tapping
          always keeps working either way.
        </p>
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>Provider</label>
            <select
              value={settings.survey_lookup_provider || ""}
              onChange={(e) => setSettings({ ...settings, survey_lookup_provider: e.target.value || null })}
            >
              <option value="">Off</option>
              <option value="legiscore">LegiScore</option>
              <option value="mahabhumi">MahaBhumi (not yet supported)</option>
            </select>
          </div>
          <div className="pk-field">
            <label>API Key</label>
            <input
              type="password"
              value={settings.survey_lookup_api_key || ""}
              onChange={(e) => setSettings({ ...settings, survey_lookup_api_key: e.target.value })}
            />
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
                : { background: "var(--pk-rose-light)", color: "var(--pk-danger)" }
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

      {user?.role === "owner" && <UsersCard />}
    </div>
  );
}

function UsersCard() {
  const { user: me } = useAuth();
  const [users, setUsers] = useState<AppUser[] | null>(null);
  const [username, setUsername] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("operator");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function load() {
    api.get<AppUser[]>("/api/auth/users").then(setUsers);
  }

  useEffect(() => {
    load();
  }, []);

  async function createUser() {
    setError(null);
    setCreating(true);
    try {
      await api.post("/api/auth/users", { username, name, password, role });
      setUsername("");
      setName("");
      setPassword("");
      setRole("operator");
      load();
    } catch (e: any) {
      setError(e.message || "Could not create user.");
    } finally {
      setCreating(false);
    }
  }

  async function toggleActive(u: AppUser) {
    setError(null);
    try {
      await api.put(`/api/auth/users/${u.id}/${u.is_active ? "deactivate" : "activate"}`);
      load();
    } catch (e: any) {
      setError(e.message || "Could not update that account.");
    }
  }

  return (
    <div className="pk-card">
      <div className="pk-card-title">Users</div>
      <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginBottom: 10 }}>
        Owner-only. Each account has its own login, so actions like recording a pre-sanction can be traced to who
        actually did them.
      </div>

      {error && (
        <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 10 }}>
          {error}
        </div>
      )}

      {users && (
        <table className="pk-table" style={{ marginBottom: 14 }}>
          <thead>
            <tr>
              <th>Username</th>
              <th>Name</th>
              <th>Role</th>
              <th>Status</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id}>
                <td>{u.username}</td>
                <td>{u.name}</td>
                <td>{u.role}</td>
                <td>{u.is_active ? "Active" : "Deactivated"}</td>
                <td>
                  {u.id === me?.id ? (
                    <span style={{ fontSize: 12, color: "var(--pk-text-muted)" }}>This is you</span>
                  ) : (
                    <button
                      className="pk-btn secondary"
                      type="button"
                      onClick={() => toggleActive(u)}
                      style={{ padding: "4px 10px", fontSize: 12.5 }}
                    >
                      {u.is_active ? "Deactivate" : "Activate"}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <div className="pk-field-grid">
        <div className="pk-field">
          <label>Username</label>
          <input value={username} onChange={(e) => setUsername(e.target.value)} />
        </div>
        <div className="pk-field">
          <label>Full Name</label>
          <input value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div className="pk-field">
          <label>Password</label>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </div>
        <div className="pk-field">
          <label>Role</label>
          <select value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="operator">Operator</option>
            <option value="owner">Owner</option>
          </select>
        </div>
      </div>
      <button
        className="pk-btn secondary"
        type="button"
        onClick={createUser}
        disabled={!username || !name || password.length < 6 || creating}
        style={{ marginTop: 10 }}
      >
        {creating ? "Adding..." : "Add user"}
      </button>
    </div>
  );
}
