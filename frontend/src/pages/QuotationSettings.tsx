import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { Product, ProductCategory, QuotationSettings as QuotationSettingsType } from "../api/types";

export default function QuotationSettings() {
  const categories = useQuery({
    queryKey: ["product-categories"],
    queryFn: () => api.get<ProductCategory[]>("/api/products/categories"),
  });
  const [rates, setRates] = useState<Record<number, { rate?: number; govtRate?: number; gstPct?: number }>>({});
  const [saved, setSaved] = useState<number | null>(null);

  async function saveRate(product: Product) {
    const patch = rates[product.id] || {};
    const rupeesValue = patch.rate ?? product.default_rate_paise / 100;
    const govtRupeesValue = patch.govtRate ?? (product.govt_rate_paise ?? 0) / 100;
    const gstPctValue = patch.gstPct ?? product.gst_pct;
    await api.put(
      `/api/products/${product.id}?default_rate_paise=${Math.round(rupeesValue * 100)}&govt_rate_paise=${Math.round(
        govtRupeesValue * 100
      )}&gst_pct=${gstPctValue}`
    );
    setSaved(product.id);
    setTimeout(() => setSaved(null), 1200);
  }

  return (
    <div>
      <div className="pk-page-header">
        <h1>Quotation Settings</h1>
      </div>

      <div className="pk-card">
        <div className="pk-card-title">Rate card — what the shop charges, and the government rate, for each size</div>
        <p style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: -6, marginBottom: 10 }}>
          Purchase GST % is only a suggestion pre-filled into Purchase entry's own GST field for this product (still
          editable per bill there) — it's the rate the shop is charged buying this product, never the rate charged to
          the farmer, which stays on the Quotation itself regardless of product.
        </p>
        <table className="pk-table">
          <thead>
            <tr>
              <th>Item</th>
              <th>Size</th>
              <th>Government Rate</th>
              <th>Shop Price</th>
              <th>Purchase GST %</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(categories.data || []).flatMap((cat) =>
              cat.products.map((p) => (
                <tr key={p.id}>
                  <td>{cat.name}</td>
                  <td>{p.size_spec}</td>
                  <td>
                    <input
                      type="number"
                      defaultValue={(p.govt_rate_paise ?? 0) / 100}
                      style={{ width: 100 }}
                      onChange={(e) =>
                        setRates({ ...rates, [p.id]: { ...rates[p.id], govtRate: Number(e.target.value) } })
                      }
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      defaultValue={p.default_rate_paise / 100}
                      style={{ width: 100 }}
                      onChange={(e) => setRates({ ...rates, [p.id]: { ...rates[p.id], rate: Number(e.target.value) } })}
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      defaultValue={p.gst_pct}
                      style={{ width: 70 }}
                      onChange={(e) => setRates({ ...rates, [p.id]: { ...rates[p.id], gstPct: Number(e.target.value) } })}
                    />
                  </td>
                  <td>
                    <button className="pk-btn secondary" type="button" onClick={() => saveRate(p)}>
                      {saved === p.id ? "Saved" : "Save"}
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <QuotationDefaultsCard />
    </div>
  );
}

function QuotationDefaultsCard() {
  const qc = useQueryClient();
  const crops = useQuery({ queryKey: ["crops"], queryFn: () => api.get<any[]>("/api/crops") });
  const settings = useQuery({
    queryKey: ["quotation-settings"],
    queryFn: () => api.get<QuotationSettingsType>("/api/quotation-settings"),
  });

  const [terms, setTerms] = useState("");
  const [cropId, setCropId] = useState<number | "">("");
  const [spacing, setSpacing] = useState("");
  const [irrigationSetType, setIrrigationSetType] = useState("Inline");
  const [cgst, setCgst] = useState("2.5");
  const [sgst, setSgst] = useState("2.5");
  const [fileExpense, setFileExpense] = useState("0");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!settings.data) return;
    setTerms(settings.data.terms_text || "");
    setCropId(settings.data.default_crop_id ?? "");
    setSpacing(settings.data.default_spacing_label || "");
    setIrrigationSetType(settings.data.default_irrigation_set_type || "Inline");
    setCgst(String(settings.data.default_cgst_pct));
    setSgst(String(settings.data.default_sgst_pct));
    setFileExpense(String(settings.data.default_file_expense_paise / 100));
  }, [settings.data]);

  async function save() {
    setSaving(true);
    try {
      await api.put("/api/quotation-settings", {
        terms_text: terms || null,
        default_crop_id: cropId || null,
        default_spacing_label: spacing || null,
        default_irrigation_set_type: irrigationSetType,
        default_cgst_pct: Number(cgst) || 0,
        default_sgst_pct: Number(sgst) || 0,
        default_file_expense_paise: Math.round(Number(fileExpense || 0) * 100),
      });
      qc.invalidateQueries({ queryKey: ["quotation-settings"] });
      setSaved(true);
      setTimeout(() => setSaved(false), 1500);
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <div className="pk-card">
        <div className="pk-card-title" style={{ display: "flex", justifyContent: "space-between" }}>
          <span>On the printed sheet</span>
          <span style={{ fontSize: 11.5, color: "var(--pk-text-muted)", fontWeight: 400 }}>
            Carried at the foot of every quotation.
          </span>
        </div>
        <div className="pk-field" style={{ marginTop: 8 }}>
          <label>Terms</label>
          <textarea
            value={terms}
            onChange={(e) => setTerms(e.target.value)}
            rows={4}
            style={{ width: "100%", fontFamily: "inherit", fontSize: 13 }}
          />
        </div>
      </div>

      <div className="pk-card">
        <div className="pk-card-title" style={{ display: "flex", justifyContent: "space-between" }}>
          <span>A new quotation opens with</span>
          <span style={{ fontSize: 11.5, color: "var(--pk-text-muted)", fontWeight: 400 }}>
            Filled in already, and typed over whenever a job differs.
          </span>
        </div>
        <div className="pk-field-grid" style={{ marginTop: 8 }}>
          <div className="pk-field">
            <label>Crop</label>
            <select value={cropId} onChange={(e) => setCropId(e.target.value ? Number(e.target.value) : "")}>
              <option value="">--</option>
              {(crops.data || []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name_en}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field">
            <label>Spacing</label>
            <input value={spacing} onChange={(e) => setSpacing(e.target.value)} placeholder="1.20 x 0.60 m" />
          </div>
          <div className="pk-field">
            <label>Inline / Online</label>
            <select value={irrigationSetType} onChange={(e) => setIrrigationSetType(e.target.value)}>
              <option value="Inline">Inline</option>
              <option value="Online">Online</option>
            </select>
          </div>
          <div className="pk-field">
            <label>CGST</label>
            <input type="number" value={cgst} onChange={(e) => setCgst(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>SGST</label>
            <input type="number" value={sgst} onChange={(e) => setSgst(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>File Expense</label>
            <input type="number" value={fileExpense} onChange={(e) => setFileExpense(e.target.value)} />
          </div>
        </div>
        <button className="pk-btn" type="button" onClick={save} disabled={saving} style={{ marginTop: 10 }}>
          {saving ? "Saving..." : saved ? "Saved" : "Save"}
        </button>
      </div>
    </>
  );
}
