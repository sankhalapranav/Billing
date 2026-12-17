import { Fragment, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { APP_NAME } from "../branding";
import { useAuth } from "../auth/AuthContext";
import { useBusiness } from "../business/BusinessContext";
import { hasCapability } from "../business/permissions";
import { BUSINESS_ROLES, CAPABILITIES } from "../api/types";
import type {
  AuditLogRow,
  AuthorizedDistrict,
  AuthorizedManufacturer,
  BusinessInvite,
  BusinessMember,
  District,
  ManufacturerMasterEntry,
  ManufacturerRequest,
  VersionInfo,
} from "../api/types";
import {
  disableBiometricLogin,
  enableBiometricLogin,
  isBiometricLockEnabled,
  isBiometricSupported,
  isNativeAndroid,
} from "../lib/biometricLock";

export default function Settings() {
  const { user, refresh } = useAuth();
  const { activeBusiness } = useBusiness();
  const activeBusinessRole = activeBusiness?.role;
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
      // disableBiometricLogin() also moves the live session token back
      // into plain storage, so this never accidentally signs anyone out.
      setBiometricBusy(true);
      try {
        await disableBiometricLogin();
        setBiometricEnabled(false);
      } finally {
        setBiometricBusy(false);
      }
      return;
    }
    setBiometricBusy(true);
    try {
      // enableBiometricLogin()'s own native call is what shows the
      // fingerprint/face prompt -- a success there both confirms it
      // works AND moves the session token into Keystore-backed secure
      // storage in the same step (see lib/biometricLock.ts).
      const outcome = await enableBiometricLogin();
      if (outcome === "enabled") {
        setBiometricEnabled(true);
      } else if (outcome === "unavailable") {
        setBiometricMessage("No fingerprint or face is set up on this phone yet. Add one in your phone's settings first.");
      } else if (outcome === "no_session") {
        setBiometricMessage("Something went wrong finding your current session -- try logging out and back in, then try again.");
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
      // A plain fetch(), not api.post() (that always JSON-encodes its
      // body, which can't carry a file) -- so the X-Business-Id header
      // every other request gets from client.ts has to be added here by
      // hand, or this would silently act on whichever business happens
      // to be this account's first/oldest membership instead of the one
      // actually active in the Business Switcher.
      const resp = await fetch(api.printUrl("/api/settings/logo"), { method: "POST", body: form, credentials: "include" });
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
      {user?.is_superadmin && (
        <div className="pk-card" style={{ background: "var(--pk-teal-light)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div>
              <div className="pk-card-title" style={{ margin: 0 }}>Super Admin</div>
              <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)" }}>
                Review manufacturers businesses have requested that aren't in the shared master list yet.
              </div>
            </div>
            <Link to="/manufacturer-requests-admin" className="pk-btn">
              Review requests
            </Link>
          </div>
        </div>
      )}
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
          Install the {APP_NAME} Android app on your phone and sign in with the same username and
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
              Enable Biometric Login
            </label>
          </div>
        )}
        {biometricSupported && (
          <p style={{ fontSize: 12, color: "var(--pk-text-muted)", marginTop: 4, marginBottom: 0 }}>
            When on, opening the app on this phone asks for your fingerprint or face before showing any data --
            your sign-in itself is stored securely on this phone (Android's own hardware-backed keystore) and
            only unlocked by a successful check, not just hidden behind a screen. If the check ever fails or
            your fingerprint/face setup changes, you can always sign in with your password instead.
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

      {activeBusiness && hasCapability(activeBusinessRole, "manage_staff") && <StaffCard businessId={activeBusiness.id} />}
      {activeBusiness && hasCapability(activeBusinessRole, "manage_settings") && (
        <ManufacturerAndDistrictAuthorizationCard businessId={activeBusiness.id} gstin={settings?.gstin} />
      )}
      {activeBusiness && hasCapability(activeBusinessRole, "view_audit_log") && <AuditLogCard businessId={activeBusiness.id} />}
      <AboutCard />
    </div>
  );
}

// Every client (Windows desktop launcher, Android, web) always loads this
// same cloud-served page fresh, so this is the one place that can honestly
// answer "which version am I running" for all three -- see
// backend/app/version.py's own docstring for why frontend/backend report
// one shared version+commit+build-time rather than two independently
// drifting numbers (they're built and deployed together, atomically).
// Polling for a changed git_commit is how this page notices a newer
// deploy has landed since it was first opened, without needing a service
// worker or any native update mechanism at all.
function AboutCard() {
  const [info, setInfo] = useState<VersionInfo | null>(null);
  const [initialCommit, setInitialCommit] = useState<string | null>(null);
  const [updateAvailable, setUpdateAvailable] = useState(false);

  // The Windows desktop launcher appends its own version as a query
  // param (see desktop_app.py's LAUNCHER_VERSION) -- absent on Android/web,
  // where there's no separate native launcher to version at all.
  const launcherVersion = new URLSearchParams(window.location.search).get("launcherVersion");

  useEffect(() => {
    let cancelled = false;
    function poll() {
      api
        .get<VersionInfo>("/api/version")
        .then((v) => {
          if (cancelled) return;
          setInfo(v);
          setInitialCommit((prev) => prev ?? v.git_commit);
        })
        .catch(() => {
          /* offline or cloud unreachable -- just leave the last-known info showing */
        });
    }
    poll();
    const interval = setInterval(poll, 5 * 60 * 1000);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, []);

  useEffect(() => {
    if (info && initialCommit && info.git_commit !== "unknown" && info.git_commit !== initialCommit) {
      setUpdateAvailable(true);
    }
  }, [info, initialCommit]);

  return (
    <div className="pk-card">
      <div className="pk-card-title">About {APP_NAME}</div>
      {updateAvailable && (
        <div
          className="pk-checklist-item"
          style={{ background: "var(--pk-teal-light)", color: "var(--pk-teal-dark)", marginBottom: 10 }}
        >
          A newer version has been deployed since this page loaded.{" "}
          <button
            type="button"
            className="pk-btn secondary"
            style={{ marginLeft: 8, padding: "2px 10px", fontSize: 12.5 }}
            onClick={() => window.location.reload()}
          >
            Refresh now
          </button>
        </div>
      )}
      <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", display: "grid", gap: 4 }}>
        <div>
          Version <b>{info?.version ?? "..."}</b>
        </div>
        <div>Commit {info?.git_commit ?? "..."}</div>
        <div>Deployed {info?.build_timestamp ?? "..."}</div>
        {launcherVersion && <div>Windows launcher v{launcherVersion}</div>}
        <div style={{ marginTop: 4 }}>
          {APP_NAME} always loads the latest version from the cloud on refresh or restart — there is nothing to
          reinstall for an update. Press Ctrl+R (or restart the app) any time to reload the latest version.
        </div>
      </div>
    </div>
  );
}

function ManufacturerAndDistrictAuthorizationCard({ businessId, gstin }: { businessId: number; gstin?: string | null }) {
  const [authorizedManufacturers, setAuthorizedManufacturers] = useState<AuthorizedManufacturer[] | null>(null);
  const [authorizedDistricts, setAuthorizedDistricts] = useState<AuthorizedDistrict[] | null>(null);
  const [allDistricts, setAllDistricts] = useState<District[] | null>(null);
  const [manufacturerSearch, setManufacturerSearch] = useState("");
  const [manufacturerResults, setManufacturerResults] = useState<ManufacturerMasterEntry[]>([]);
  const [selectedDistrictId, setSelectedDistrictId] = useState<number | "">("");
  const [myRequests, setMyRequests] = useState<ManufacturerRequest[] | null>(null);
  const [requesting, setRequesting] = useState(false);
  const [requestSent, setRequestSent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function load() {
    api.get<AuthorizedManufacturer[]>(`/api/businesses/${businessId}/authorized-manufacturers`).then(setAuthorizedManufacturers);
    api.get<AuthorizedDistrict[]>(`/api/businesses/${businessId}/authorized-districts`).then(setAuthorizedDistricts);
    api.get<ManufacturerRequest[]>("/api/manufacturer-requests/mine").then(setMyRequests);
  }

  useEffect(() => {
    load();
    api.get<District[]>("/api/locations/districts").then(setAllDistricts);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [businessId]);

  useEffect(() => {
    const handle = setTimeout(() => {
      api
        .get<ManufacturerMasterEntry[]>(`/api/manufacturer-master${manufacturerSearch ? `?search=${encodeURIComponent(manufacturerSearch)}` : ""}`)
        .then(setManufacturerResults)
        .catch(() => setManufacturerResults([]));
    }, 250);
    return () => clearTimeout(handle);
  }, [manufacturerSearch]);

  async function authorizeManufacturer(masterId: number) {
    setError(null);
    setBusy(true);
    try {
      await api.post(`/api/businesses/${businessId}/authorized-manufacturers`, { manufacturer_master_id: masterId });
      setManufacturerSearch("");
      load();
    } catch (e: any) {
      setError(e.message || "Could not authorise that manufacturer.");
    } finally {
      setBusy(false);
    }
  }

  async function requestNewManufacturer() {
    if (!manufacturerSearch.trim()) return;
    setError(null);
    setRequesting(true);
    try {
      await api.post("/api/manufacturer-requests", { name: manufacturerSearch.trim() });
      setManufacturerSearch("");
      setRequestSent(true);
      load();
    } catch (e: any) {
      setError(e.message || "Could not submit that request.");
    } finally {
      setRequesting(false);
    }
  }

  async function revokeManufacturer(companyId: number) {
    setError(null);
    try {
      await api.delete(`/api/businesses/${businessId}/authorized-manufacturers/${companyId}`);
      load();
    } catch (e: any) {
      setError(e.message || "Could not remove that manufacturer.");
    }
  }

  async function authorizeDistrict() {
    if (selectedDistrictId === "") return;
    setError(null);
    setBusy(true);
    try {
      await api.post(`/api/businesses/${businessId}/authorized-districts`, { district_id: selectedDistrictId });
      setSelectedDistrictId("");
      load();
    } catch (e: any) {
      setError(e.message || "Could not authorise that district.");
    } finally {
      setBusy(false);
    }
  }

  async function revokeDistrict(id: number) {
    setError(null);
    try {
      await api.delete(`/api/businesses/${businessId}/authorized-districts/${id}`);
      load();
    } catch (e: any) {
      setError(e.message || "Could not remove that district.");
    }
  }

  const availableDistricts = (allDistricts ?? []).filter(
    (d) => !(authorizedDistricts ?? []).some((a) => a.district_id === d.id)
  );

  return (
    <div className="pk-card">
      <div className="pk-card-title">Manufacturers &amp; Districts for Scheme Filing</div>
      <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginBottom: 10 }}>
        Your GST registration ({gstin || "not set -- add a GSTIN above first"}) may authorise up to 2 manufacturers and 2
        districts. Once you add a district here, government scheme filing for any other district is blocked -- ordinary
        farmer, land and sales records are never affected.
      </div>

      {error && (
        <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 10 }}>
          {error}
        </div>
      )}

      <div style={{ fontWeight: 600, fontSize: 13.5, marginBottom: 6 }}>Authorised manufacturers ({(authorizedManufacturers ?? []).length}/2)</div>
      {authorizedManufacturers && authorizedManufacturers.length > 0 && (
        <table className="pk-table" style={{ marginBottom: 10 }}>
          <tbody>
            {authorizedManufacturers.map((m) => (
              <tr key={m.manufacturing_company_id}>
                <td>{m.name}</td>
                <td style={{ textAlign: "right" }}>
                  <button
                    className="pk-btn secondary"
                    type="button"
                    onClick={() => revokeManufacturer(m.manufacturing_company_id)}
                    style={{ padding: "4px 10px", fontSize: 12.5 }}
                  >
                    Remove
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {(authorizedManufacturers ?? []).length < 2 && (
        <div className="pk-field" style={{ marginBottom: 16 }}>
          <label>Search the manufacturer master</label>
          <input
            value={manufacturerSearch}
            onChange={(e) => {
              setManufacturerSearch(e.target.value);
              setRequestSent(false);
            }}
            placeholder="Type a manufacturer name..."
          />
          {manufacturerSearch && manufacturerResults.length > 0 && (
            <div className="pk-table" style={{ marginTop: 6, maxHeight: 220, overflowY: "auto" }}>
              {manufacturerResults.map((m) => (
                <div
                  key={m.id}
                  style={{ padding: "6px 8px", display: "flex", justifyContent: "space-between", alignItems: "center", borderBottom: "1px solid var(--pk-border)" }}
                >
                  <span style={{ fontSize: 13 }}>
                    {m.name}
                    <span style={{ color: "var(--pk-text-muted)", fontSize: 11.5 }}> -- {m.review_status}</span>
                  </span>
                  <button className="pk-btn secondary" type="button" disabled={busy} onClick={() => authorizeManufacturer(m.id)} style={{ padding: "3px 8px", fontSize: 12 }}>
                    Authorise
                  </button>
                </div>
              ))}
            </div>
          )}
          {manufacturerSearch.trim() && manufacturerResults.length === 0 && !requestSent && (
            <div style={{ marginTop: 8, display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
              <span style={{ fontSize: 12.5, color: "var(--pk-text-muted)" }}>
                Not in the master list yet?
              </span>
              <button className="pk-btn secondary" type="button" disabled={requesting} onClick={requestNewManufacturer} style={{ padding: "4px 10px", fontSize: 12.5 }}>
                {requesting ? "Submitting..." : `Request "${manufacturerSearch.trim()}"`}
              </button>
            </div>
          )}
          {requestSent && (
            <div style={{ marginTop: 8, fontSize: 12.5, color: "var(--pk-text-muted)" }}>
              Request submitted -- it'll appear below once a Super Admin reviews it, and you can then authorise it like any other
              manufacturer.
            </div>
          )}
        </div>
      )}

      {myRequests && myRequests.length > 0 && (
        <div style={{ marginBottom: 16 }}>
          <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 6 }}>Your manufacturer requests</div>
          <table className="pk-table">
            <tbody>
              {myRequests.map((r) => (
                <tr key={r.id}>
                  <td>{r.name}</td>
                  <td>
                    {r.status === "pending" && <span className="pk-badge">PENDING REVIEW</span>}
                    {r.status === "approved" && <span className="pk-badge" style={{ background: "var(--pk-teal-light)" }}>APPROVED -- SEARCH ABOVE TO AUTHORISE</span>}
                    {r.status === "rejected" && (
                      <span style={{ color: "var(--pk-danger)", fontSize: 12 }}>Rejected{r.rejection_reason ? `: ${r.rejection_reason}` : ""}</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div style={{ fontWeight: 600, fontSize: 13.5, marginBottom: 6, paddingTop: 10, borderTop: "1px solid var(--pk-border)" }}>
        Authorised districts for scheme filing ({(authorizedDistricts ?? []).length}/2)
      </div>
      {authorizedDistricts && authorizedDistricts.length > 0 && (
        <table className="pk-table" style={{ marginBottom: 10 }}>
          <tbody>
            {authorizedDistricts.map((d) => (
              <tr key={d.id}>
                <td>{d.district_name_en}</td>
                <td style={{ textAlign: "right" }}>
                  <button className="pk-btn secondary" type="button" onClick={() => revokeDistrict(d.id)} style={{ padding: "4px 10px", fontSize: 12.5 }}>
                    Remove
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {(authorizedDistricts ?? []).length < 2 && (
        <div style={{ display: "flex", gap: 8, alignItems: "flex-end" }}>
          <div className="pk-field" style={{ flex: 1 }}>
            <label>District</label>
            <select value={selectedDistrictId} onChange={(e) => setSelectedDistrictId(e.target.value ? Number(e.target.value) : "")}>
              <option value="">Select a district...</option>
              {availableDistricts.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name_en}
                </option>
              ))}
            </select>
          </div>
          <button className="pk-btn secondary" type="button" disabled={selectedDistrictId === "" || busy} onClick={authorizeDistrict}>
            Add
          </button>
        </div>
      )}
    </div>
  );
}

function StaffCard({ businessId }: { businessId: number }) {
  const { user: me } = useAuth();
  const [members, setMembers] = useState<BusinessMember[] | null>(null);
  const [invites, setInvites] = useState<BusinessInvite[] | null>(null);
  const [username, setUsername] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<string>(BUSINESS_ROLES[0].value);
  const [inviteRole, setInviteRole] = useState<string>(BUSINESS_ROLES[0].value);
  const [creating, setCreating] = useState(false);
  const [inviting, setInviting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [permissionsOpenFor, setPermissionsOpenFor] = useState<number | null>(null);
  const [savingPermissions, setSavingPermissions] = useState(false);

  function load() {
    api.get<BusinessMember[]>(`/api/businesses/${businessId}/members`).then(setMembers);
    api.get<BusinessInvite[]>(`/api/businesses/${businessId}/invitations`).then(setInvites);
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [businessId]);

  async function createStaff() {
    setError(null);
    setCreating(true);
    try {
      await api.post(`/api/businesses/${businessId}/staff/new`, { username, name, password, role });
      setUsername("");
      setName("");
      setPassword("");
      setRole(BUSINESS_ROLES[0].value);
      load();
    } catch (e: any) {
      setError(e.message || "Could not create that account.");
    } finally {
      setCreating(false);
    }
  }

  async function toggleActive(m: BusinessMember) {
    setError(null);
    try {
      await api.put(`/api/businesses/${businessId}/members/${m.id}`, { is_active: !m.is_active });
      load();
    } catch (e: any) {
      setError(e.message || "Could not update that staff member.");
    }
  }

  async function changeRole(m: BusinessMember, newRole: string) {
    setError(null);
    try {
      await api.put(`/api/businesses/${businessId}/members/${m.id}`, { role: newRole });
      load();
    } catch (e: any) {
      setError(e.message || "Could not change that role.");
    }
  }

  async function toggleCapability(m: BusinessMember, capability: string, checked: boolean) {
    setError(null);
    setSavingPermissions(true);
    const next = checked ? [...m.capabilities, capability] : m.capabilities.filter((c) => c !== capability);
    try {
      await api.put(`/api/businesses/${businessId}/members/${m.id}`, { capabilities: next });
      load();
    } catch (e: any) {
      setError(e.message || "Could not update that permission.");
    } finally {
      setSavingPermissions(false);
    }
  }

  async function createInvite() {
    setError(null);
    setInviting(true);
    try {
      await api.post(`/api/businesses/${businessId}/invitations`, { role: inviteRole, expires_in_hours: 168 });
      load();
    } catch (e: any) {
      setError(e.message || "Could not create an invite.");
    } finally {
      setInviting(false);
    }
  }

  async function revokeInvite(id: number) {
    setError(null);
    try {
      await api.delete(`/api/businesses/${businessId}/invitations/${id}`);
      load();
    } catch (e: any) {
      setError(e.message || "Could not revoke that invite.");
    }
  }

  const activeInvites = (invites ?? []).filter((i) => !i.is_revoked && !i.redeemed_by_user_id && new Date(i.expires_at) > new Date());

  return (
    <div className="pk-card">
      <div className="pk-card-title">Staff</div>
      <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginBottom: 10 }}>
        Everyone listed here can act in this business only -- the same account can belong to other businesses with a
        completely different role there. Each account has its own login, so actions can be traced to who actually did
        them.
      </div>

      {error && (
        <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 10 }}>
          {error}
        </div>
      )}

      {members && (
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
            {members.map((m) => {
              const canEditPermissions = m.role !== "owner" && m.user_id !== me?.id;
              return (
                <Fragment key={m.id}>
                  <tr>
                    <td>{m.username}</td>
                    <td>{m.name}</td>
                    <td>
                      {m.role === "owner" || m.user_id === me?.id ? (
                        m.role
                      ) : (
                        <select value={m.role} onChange={(e) => changeRole(m, e.target.value)} style={{ fontSize: 12.5 }}>
                          {BUSINESS_ROLES.map((r) => (
                            <option key={r.value} value={r.value}>
                              {r.label}
                            </option>
                          ))}
                          {!BUSINESS_ROLES.some((r) => r.value === m.role) && <option value={m.role}>{m.role}</option>}
                        </select>
                      )}
                    </td>
                    <td>{m.is_active ? "Active" : "Deactivated"}</td>
                    <td style={{ display: "flex", gap: 6, justifyContent: "flex-end" }}>
                      {m.user_id === me?.id ? (
                        <span style={{ fontSize: 12, color: "var(--pk-text-muted)" }}>This is you</span>
                      ) : m.role === "owner" ? (
                        <span style={{ fontSize: 12, color: "var(--pk-text-muted)" }}>Owner</span>
                      ) : (
                        <>
                          <button
                            className="pk-btn secondary"
                            type="button"
                            onClick={() => setPermissionsOpenFor(permissionsOpenFor === m.id ? null : m.id)}
                            style={{ padding: "4px 10px", fontSize: 12.5 }}
                          >
                            {permissionsOpenFor === m.id ? "Close" : "Permissions"}
                          </button>
                          <button
                            className="pk-btn secondary"
                            type="button"
                            onClick={() => toggleActive(m)}
                            style={{ padding: "4px 10px", fontSize: 12.5 }}
                          >
                            {m.is_active ? "Deactivate" : "Activate"}
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                  {canEditPermissions && permissionsOpenFor === m.id && (
                    <tr>
                      <td colSpan={5} style={{ background: "var(--pk-bg)" }}>
                        <div style={{ fontSize: 12.5, padding: "8px 4px" }}>
                          <div style={{ fontWeight: 600, marginBottom: 6 }}>
                            Individual permissions for {m.name} (role: {BUSINESS_ROLES.find((r) => r.value === m.role)?.label || m.role})
                          </div>
                          <div style={{ color: "var(--pk-text-muted)", marginBottom: 8 }}>
                            Grants or removes one specific capability for this person only, on top of what their role
                            normally carries -- for the rare case someone genuinely needs (or shouldn't have) just one
                            thing, without changing their role for everyone.
                          </div>
                          <div style={{ display: "grid", gap: 6 }}>
                            {CAPABILITIES.map((cap) => (
                              <label key={cap.value} style={{ display: "flex", alignItems: "flex-start", gap: 8, cursor: "pointer" }}>
                                <input
                                  type="checkbox"
                                  checked={m.capabilities.includes(cap.value)}
                                  disabled={savingPermissions}
                                  onChange={(e) => toggleCapability(m, cap.value, e.target.checked)}
                                  style={{ marginTop: 2 }}
                                />
                                <span>
                                  <b>{cap.label}</b>
                                  {cap.description && (
                                    <span style={{ color: "var(--pk-text-muted)" }}> -- {cap.description}</span>
                                  )}
                                </span>
                              </label>
                            ))}
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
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
            {BUSINESS_ROLES.map((r) => (
              <option key={r.value} value={r.value}>
                {r.label}
              </option>
            ))}
          </select>
        </div>
      </div>
      <button
        className="pk-btn secondary"
        type="button"
        onClick={createStaff}
        disabled={!username || !name || password.length < 6 || creating}
        style={{ marginTop: 10 }}
      >
        {creating ? "Adding..." : "Add staff (new account)"}
      </button>

      <div style={{ marginTop: 22, paddingTop: 16, borderTop: "1px solid var(--pk-border)" }}>
        <div style={{ fontWeight: 600, fontSize: 13.5, marginBottom: 6 }}>Invite someone who already has (or will make) their own account</div>
        <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginBottom: 10 }}>
          Share the code below plus this business's id ({businessId}) -- they enter both on their own "Join a
          Business" screen after signing up or logging in.
        </div>
        {activeInvites.length > 0 && (
          <table className="pk-table" style={{ marginBottom: 10 }}>
            <thead>
              <tr>
                <th>Code</th>
                <th>Role</th>
                <th>Expires</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {activeInvites.map((i) => (
                <tr key={i.id}>
                  <td style={{ fontFamily: "monospace", letterSpacing: 1 }}>{i.code}</td>
                  <td>{BUSINESS_ROLES.find((r) => r.value === i.role)?.label ?? i.role}</td>
                  <td>{new Date(i.expires_at).toLocaleString()}</td>
                  <td>
                    <button className="pk-btn secondary" type="button" onClick={() => revokeInvite(i.id)} style={{ padding: "4px 10px", fontSize: 12.5 }}>
                      Revoke
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <div style={{ display: "flex", gap: 10, alignItems: "flex-end" }}>
          <div className="pk-field" style={{ margin: 0 }}>
            <label>Role for this invite</label>
            <select value={inviteRole} onChange={(e) => setInviteRole(e.target.value)}>
              {BUSINESS_ROLES.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </select>
          </div>
          <button className="pk-btn secondary" type="button" onClick={createInvite} disabled={inviting}>
            {inviting ? "Creating..." : "Generate invite code"}
          </button>
        </div>
      </div>
    </div>
  );
}

function AuditLogCard({ businessId }: { businessId: number }) {
  const [rows, setRows] = useState<AuditLogRow[] | null>(null);

  useEffect(() => {
    api.get<AuditLogRow[]>(`/api/businesses/${businessId}/audit-log`).then(setRows);
  }, [businessId]);

  return (
    <div className="pk-card">
      <div className="pk-card-title">Audit Log</div>
      <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginBottom: 10 }}>
        Staff, role and configuration changes for this business, most recent first.
      </div>
      {rows && (
        <table className="pk-table">
          <thead>
            <tr>
              <th>When</th>
              <th>Who</th>
              <th>Action</th>
              <th>Detail</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td style={{ whiteSpace: "nowrap" }}>{new Date(r.occurred_at).toLocaleString()}</td>
                <td>{r.user_name ?? "-"}</td>
                <td>{r.action}</td>
                <td>{r.detail ?? ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
