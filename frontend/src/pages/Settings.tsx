import { useEffect, useState } from "react";
import { api } from "../api/client";

export default function Settings() {
  const [settings, setSettings] = useState<any>(null);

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
    </div>
  );
}
