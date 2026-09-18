import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Farmer, Quotation, QuotationItem } from "../api/types";

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export default function QuotationDetail() {
  const { t } = useTranslation();
  const params = useParams();
  const navigate = useNavigate();
  const isNew = params.id === "new";
  const [quotation, setQuotation] = useState<Quotation | null>(null);
  const [items, setItems] = useState<QuotationItem[]>([]);
  const [farmerId, setFarmerId] = useState<number | null>(null);
  const [schemeId, setSchemeId] = useState<number | null>(null);
  const [cgst, setCgst] = useState(2.5);
  const [sgst, setSgst] = useState(2.5);
  const [subsidy, setSubsidy] = useState(0);

  const farmers = useQuery({ queryKey: ["farmers"], queryFn: () => api.get<Farmer[]>("/api/farmers") });
  const schemes = useQuery({ queryKey: ["schemes"], queryFn: () => api.get<any[]>("/api/schemes") });

  useEffect(() => {
    if (!isNew && params.id) {
      api.get<Quotation>(`/api/quotations/${params.id}`).then((q) => {
        setQuotation(q);
        setItems(q.items);
        setFarmerId(q.farmer_id);
        setSchemeId(q.scheme_id);
        setCgst(q.cgst_pct);
        setSgst(q.sgst_pct);
        setSubsidy(q.subsidy_pct);
      });
    }
  }, [isNew, params.id]);

  async function onSchemeChange(id: number | null) {
    setSchemeId(id);
    // New quotations only -- an existing one's tax rates were already
    // chosen (or edited) once and shouldn't be silently overwritten.
    if (!quotation && id) {
      const settings = await api.get<any>(`/api/schemes/${id}/settings`).catch(() => null);
      if (settings) {
        setCgst(settings.cgst_pct);
        setSgst(settings.sgst_pct);
      }
    }
  }

  function addItem() {
    setItems([...items, { description: "", quantity: 0, unit: "No.", rate_paise: 0, product_id: null, sort_order: items.length }]);
  }

  function updateItem(i: number, patch: Partial<QuotationItem>) {
    setItems(items.map((it, idx) => (idx === i ? { ...it, ...patch } : it)));
  }

  async function save() {
    if (!farmerId) return;
    const payload = {
      farmer_id: farmerId,
      scheme_file_id: quotation?.scheme_file_id ?? null,
      scheme_id: schemeId,
      date: quotation?.date || new Date().toISOString().slice(0, 10),
      cgst_pct: cgst,
      sgst_pct: sgst,
      subsidy_pct: subsidy,
      items,
    };
    const saved = quotation
      ? await api.put<Quotation>(`/api/quotations/${quotation.id}`, payload)
      : await api.post<Quotation>("/api/quotations", payload);
    setQuotation(saved);
    setItems(saved.items);
    if (isNew) navigate(`/quotations/${saved.id}`, { replace: true });
  }

  const subtotal = items.reduce((s, i) => s + i.quantity * i.rate_paise, 0);

  return (
    <div>
      <div className="pk-card">
        <div className="pk-card-title">{quotation ? quotation.quotation_number : t("dashboard.newQuotation")}</div>
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>{t("farmer.name")}</label>
            <select value={farmerId ?? ""} onChange={(e) => setFarmerId(Number(e.target.value))}>
              <option value="">--</option>
              {(farmers.data || []).map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name} — {f.mobile}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field">
            <label>{t("farmer.scheme")}</label>
            <select
              value={schemeId ?? ""}
              disabled={!!quotation?.scheme_file_id}
              onChange={(e) => onSchemeChange(e.target.value ? Number(e.target.value) : null)}
            >
              <option value="">--</option>
              {(schemes.data || [])
                .filter((s: any) => s.is_active)
                .map((s: any) => (
                  <option key={s.id} value={s.id}>
                    {s.name_en}
                    {!s.is_built ? " (not set up yet)" : ""}
                  </option>
                ))}
            </select>
            {quotation?.scheme_file_id && (
              <span style={{ fontSize: 11, color: "var(--pk-text-muted)" }}>Set by the scheme file this came from</span>
            )}
          </div>
          <div className="pk-field">
            <label>{t("quotation.cgst")} %</label>
            <input type="number" value={cgst} onChange={(e) => setCgst(Number(e.target.value))} />
          </div>
          <div className="pk-field">
            <label>{t("quotation.sgst")} %</label>
            <input type="number" value={sgst} onChange={(e) => setSgst(Number(e.target.value))} />
          </div>
          <div className="pk-field">
            <label>{t("quotation.subsidy")} %</label>
            <input type="number" value={subsidy} onChange={(e) => setSubsidy(Number(e.target.value))} />
          </div>
        </div>
      </div>

      <div className="pk-card">
        <table className="pk-table">
          <thead>
            <tr>
              <th>Material</th>
              <th>Qty</th>
              <th>Unit</th>
              <th>Rate</th>
              <th>Amount</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item, i) => (
              <tr key={i}>
                <td>
                  <input value={item.description} onChange={(e) => updateItem(i, { description: e.target.value })} style={{ width: "100%" }} />
                </td>
                <td>
                  <input type="number" value={item.quantity} onChange={(e) => updateItem(i, { quantity: Number(e.target.value) })} style={{ width: 80 }} />
                </td>
                <td>
                  <input value={item.unit} onChange={(e) => updateItem(i, { unit: e.target.value })} style={{ width: 60 }} />
                </td>
                <td>
                  <input
                    type="number"
                    value={item.rate_paise / 100}
                    onChange={(e) => updateItem(i, { rate_paise: Math.round(Number(e.target.value) * 100) })}
                    style={{ width: 80 }}
                  />
                </td>
                <td>₹{rupees(item.quantity * item.rate_paise)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <button className="pk-btn secondary" type="button" onClick={addItem} style={{ marginTop: 8 }}>
          + Add item
        </button>
        <div style={{ textAlign: "right", marginTop: 10 }}>
          {t("quotation.subtotal")}: ₹{rupees(subtotal)}
        </div>
      </div>

      {quotation && (
        <div className="pk-card">
          <table className="pk-table" style={{ maxWidth: 360, marginLeft: "auto" }}>
            <tbody>
              <tr>
                <td>{t("quotation.subtotal")}</td>
                <td>₹{rupees(quotation.subtotal_paise)}</td>
              </tr>
              <tr>
                <td>{t("quotation.cgst")}</td>
                <td>₹{rupees(quotation.cgst_paise)}</td>
              </tr>
              <tr>
                <td>{t("quotation.sgst")}</td>
                <td>₹{rupees(quotation.sgst_paise)}</td>
              </tr>
              <tr>
                <td>
                  <b>{t("quotation.grandTotal")}</b>
                </td>
                <td>
                  <b>₹{rupees(quotation.grand_total_paise)}</b>
                </td>
              </tr>
              <tr>
                <td>{t("quotation.subsidy")}</td>
                <td>₹{rupees(quotation.subsidy_paise)}</td>
              </tr>
              <tr>
                <td style={{ color: "var(--pk-danger)" }}>
                  <b>{t("quotation.farmerPayable")}</b>
                </td>
                <td style={{ color: "var(--pk-danger)" }}>
                  <b>₹{rupees(quotation.farmer_payable_paise)}</b>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      )}

      <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
        {quotation && (
          <>
            <button className="pk-btn secondary" onClick={() => window.open(api.printUrl(`/api/quotations/${quotation.id}/print`), "_blank")}>
              {t("common.preview")} / {t("common.print")}
            </button>
            <button
              className="pk-btn secondary"
              onClick={async () => {
                if (quotation.scheme_file_id) {
                  const sf = await api.get<any>(`/api/scheme-files/${quotation.scheme_file_id}`);
                  if (!sf.presanction_date) {
                    const proceed = window.confirm(
                      "No pre-sanction recorded for this scheme file yet. The tax invoice is normally issued only " +
                        "after pre-sanction is approved. Convert to invoice anyway?"
                    );
                    if (!proceed) return;
                  }
                }
                const r = await api.post<{ invoice_id: number }>(`/api/quotations/${quotation.id}/convert-to-invoice`);
                // Open the full papers bundle right away -- within this same click
                // so the browser doesn't treat it as an unrequested popup.
                if (quotation.scheme_file_id) {
                  window.open(api.printUrl(`/api/scheme-files/${quotation.scheme_file_id}/papers/all`), "_blank");
                }
                navigate(`/invoices/${r.invoice_id}`);
              }}
            >
              Convert to Invoice
            </button>
          </>
        )}
        <button className="pk-btn" onClick={save}>
          {t("common.save")}
        </button>
      </div>
    </div>
  );
}
