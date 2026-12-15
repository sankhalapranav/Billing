import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";

interface BillFormatSettings {
  bill_terms: string | null;
  show_bank_details: boolean;
  bank_name: string | null;
  bank_account_number: string | null;
  bank_ifsc: string | null;
}

// Bill Format -- what prints at the foot of every Tax Invoice (terms,
// an optional bank-details block), configured once here and read by
// app/routers/invoices.py::print_invoice on every print. Separate from
// Quotation Settings' own terms_text, which only applies to quotations.
export default function BillFormat() {
  const { t } = useTranslation();
  const [settings, setSettings] = useState<BillFormatSettings | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    api.get<BillFormatSettings>("/api/settings").then(setSettings);
  }, []);

  async function save() {
    if (!settings) return;
    setSaved(false);
    const updated = await api.put<BillFormatSettings>("/api/settings", settings);
    setSettings(updated);
    setSaved(true);
  }

  if (!settings) return <div>Loading...</div>;

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("billFormat.title")}</h1>
      </div>

      <div className="pk-card">
        <div className="pk-field" style={{ maxWidth: 600 }}>
          <label>{t("billFormat.terms")}</label>
          <textarea
            rows={3}
            style={{ width: "100%", fontFamily: "inherit", fontSize: 13, padding: 8 }}
            value={settings.bill_terms || ""}
            onChange={(e) => setSettings({ ...settings, bill_terms: e.target.value })}
          />
        </div>

        <div className="pk-field" style={{ marginTop: 12 }}>
          <label>
            <input
              type="checkbox"
              checked={settings.show_bank_details}
              onChange={(e) => setSettings({ ...settings, show_bank_details: e.target.checked })}
              style={{ marginRight: 8 }}
            />
            {t("billFormat.showBankDetails")}
          </label>
        </div>

        {settings.show_bank_details && (
          <div className="pk-field-grid" style={{ marginTop: 10 }}>
            <div className="pk-field">
              <label>{t("billFormat.bankName")}</label>
              <input value={settings.bank_name || ""} onChange={(e) => setSettings({ ...settings, bank_name: e.target.value })} />
            </div>
            <div className="pk-field">
              <label>{t("billFormat.accountNumber")}</label>
              <input
                value={settings.bank_account_number || ""}
                onChange={(e) => setSettings({ ...settings, bank_account_number: e.target.value })}
              />
            </div>
            <div className="pk-field">
              <label>{t("billFormat.ifsc")}</label>
              <input value={settings.bank_ifsc || ""} onChange={(e) => setSettings({ ...settings, bank_ifsc: e.target.value })} />
            </div>
          </div>
        )}

        <div style={{ marginTop: 12 }}>
          <button className="pk-btn" type="button" onClick={save}>
            {t("common.save")}
          </button>
          {saved && <span style={{ marginLeft: 10, color: "var(--pk-teal-dark)", fontSize: 12.5 }}>{t("billFormat.saved")}</span>}
        </div>
      </div>

      <div className="pk-card">
        <div className="pk-card-title">{t("billFormat.preview")}</div>
        <div
          style={{
            border: "1px solid var(--pk-border)",
            borderRadius: 8,
            padding: 16,
            maxWidth: 500,
            background: "#fbfcfc",
            fontSize: 12,
          }}
        >
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <tbody>
              <tr>
                <td style={{ border: "1px solid #888", padding: "4px 8px" }}>Total</td>
                <td style={{ border: "1px solid #888", padding: "4px 8px", textAlign: "right" }}>
                  <b>₹10,000.00</b>
                </td>
              </tr>
            </tbody>
          </table>
          {settings.bill_terms && <div style={{ fontSize: 10, marginTop: 10 }}>{settings.bill_terms}</div>}
          {settings.show_bank_details && (settings.bank_name || settings.bank_account_number) && (
            <table style={{ marginTop: 10, width: "100%" }}>
              <tbody>
                <tr>
                  <td>
                    <b>{t("billFormat.bankDetails")}</b>
                    <br />
                    {settings.bank_name}
                    <br />
                    {settings.bank_account_number && `A/c: ${settings.bank_account_number}`}
                    {settings.bank_ifsc && ` · IFSC: ${settings.bank_ifsc}`}
                  </td>
                </tr>
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
