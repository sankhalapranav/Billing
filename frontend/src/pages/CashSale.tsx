import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { CashSale, ProductCategory } from "../api/types";

type Row = {
  mode: "product" | "custom";
  product_id: number | null;
  description: string;
  quantity: string;
  unit: string;
  rate_paise: string;
};

function emptyRow(): Row {
  return { mode: "custom", product_id: null, description: "", quantity: "1", unit: "No.", rate_paise: "" };
}

// Walk-in, pay-now-take-now billing for miscellaneous products -- the
// Quotation/Tax Invoice pipeline below is for farmers/schemes and keeps
// a running balance, neither of which applies to a counter sale that's
// paid in full and handed over on the spot. A line can be picked from
// the regular Products catalog (moves stock, see
// stock_engine.post_cash_sale_stock_out) or typed free-text for a one-off
// item that was never worth cataloguing.
export default function CashSalePage() {
  const { t } = useTranslation();
  const categories = useQuery({
    queryKey: ["product-categories"],
    queryFn: () => api.get<ProductCategory[]>("/api/products/categories"),
  });
  const settingsQuery = useQuery({ queryKey: ["settings"], queryFn: () => api.get<any>("/api/settings") });
  const recent = useQuery({ queryKey: ["cash-sales"], queryFn: () => api.get<CashSale[]>("/api/cash-sales") });

  const [customerName, setCustomerName] = useState("");
  const [customerMobile, setCustomerMobile] = useState("");
  const [rows, setRows] = useState<Row[]>([emptyRow()]);
  const [cgstPct, setCgstPct] = useState<string>("");
  const [sgstPct, setSgstPct] = useState<string>("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [lastSaved, setLastSaved] = useState<CashSale | null>(null);

  const effectiveCgst = cgstPct !== "" ? Number(cgstPct) : settingsQuery.data?.default_cgst_pct ?? 0;
  const effectiveSgst = sgstPct !== "" ? Number(sgstPct) : settingsQuery.data?.default_sgst_pct ?? 0;

  const allProducts = (categories.data || []).flatMap((cat) => cat.products.map((p) => ({ ...p, categoryName: cat.name })));

  function updateRow(i: number, patch: Partial<Row>) {
    setRows((rs) => rs.map((r, idx) => (idx === i ? { ...r, ...patch } : r)));
  }

  function pickProduct(i: number, productId: string) {
    const product = allProducts.find((p) => p.id === Number(productId));
    if (!product) {
      updateRow(i, { product_id: null });
      return;
    }
    updateRow(i, {
      product_id: product.id,
      description: `${product.categoryName} — ${product.size_spec}`,
      unit: product.unit,
      rate_paise: (product.default_rate_paise / 100).toString(),
    });
  }

  function rowAmount(r: Row): number {
    const qty = parseFloat(r.quantity) || 0;
    const rate = Math.round((parseFloat(r.rate_paise) || 0) * 100);
    return qty * rate;
  }

  const subtotalPaise = rows.reduce((sum, r) => sum + rowAmount(r), 0);
  const cgstPaise = Math.round((subtotalPaise * effectiveCgst) / 100);
  const sgstPaise = Math.round((subtotalPaise * effectiveSgst) / 100);
  const totalPaise = subtotalPaise + cgstPaise + sgstPaise;

  function rupees(paise: number) {
    return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
  }

  async function submit() {
    setError("");
    const validRows = rows.filter((r) => r.description.trim() && parseFloat(r.quantity) > 0);
    if (validRows.length === 0) {
      setError(t("cashSale.addAtLeastOneItem"));
      return;
    }
    setSaving(true);
    try {
      const created = await api.post<CashSale>(
        "/api/cash-sales",
        {
          date: new Date().toISOString().slice(0, 10),
          customer_name: customerName || null,
          customer_mobile: customerMobile || null,
          cgst_pct: effectiveCgst,
          sgst_pct: effectiveSgst,
          items: validRows.map((r, i) => ({
            product_id: r.product_id,
            description: r.description,
            quantity: parseFloat(r.quantity) || 0,
            unit: r.unit,
            rate_paise: Math.round((parseFloat(r.rate_paise) || 0) * 100),
            sort_order: i,
          })),
        },
        { queueOffline: true, isCreate: true, label: `Cash bill: ${customerName || "walk-in"}` }
      );
      setLastSaved(created);
      setCustomerName("");
      setCustomerMobile("");
      setRows([emptyRow()]);
      setCgstPct("");
      setSgstPct("");
      recent.refetch();
      // A queued (not-yet-synced) sale has only a negative placeholder id
      // -- nothing real to print yet, so this opens once it's actually on
      // the server, same as every other offline-queued create.
      if (!created.id || created.id > 0) {
        window.open(api.printUrl(`/api/cash-sales/${created.id}/print`), "_blank");
      }
    } catch (e: any) {
      setError(e?.message || "Could not save the bill.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("cashSale.title")}</h1>
      </div>
      <div className="pk-page-summary">{t("cashSale.subtitle")}</div>

      <div className="pk-card">
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>{t("cashSale.customerName")}</label>
            <input value={customerName} onChange={(e) => setCustomerName(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>{t("cashSale.customerMobile")}</label>
            <input value={customerMobile} onChange={(e) => setCustomerMobile(e.target.value)} />
          </div>
        </div>

        <table className="pk-table" style={{ marginTop: 12 }}>
          <thead>
            <tr>
              <th>{t("cashSale.item")}</th>
              <th>{t("cashSale.description")}</th>
              <th>{t("cashSale.quantity")}</th>
              <th>{t("cashSale.unit")}</th>
              <th>{t("cashSale.rate")}</th>
              <th>{t("cashSale.amount")}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                <td>
                  <div style={{ display: "flex", gap: 6 }}>
                    <select
                      value={r.mode}
                      onChange={(e) => updateRow(i, { mode: e.target.value as Row["mode"], product_id: null, description: "" })}
                    >
                      <option value="custom">{t("cashSale.customItem")}</option>
                      <option value="product">{t("cashSale.catalogProduct")}</option>
                    </select>
                    {r.mode === "product" && (
                      <select value={r.product_id ?? ""} onChange={(e) => pickProduct(i, e.target.value)}>
                        <option value="">{t("cashSale.selectProduct")}</option>
                        {(categories.data || []).map((cat) => (
                          <optgroup key={cat.id} label={cat.name}>
                            {cat.products.map((p) => (
                              <option key={p.id} value={p.id}>
                                {p.size_spec}
                              </option>
                            ))}
                          </optgroup>
                        ))}
                      </select>
                    )}
                  </div>
                </td>
                <td>
                  <input
                    value={r.description}
                    disabled={r.mode === "product" && !!r.product_id}
                    onChange={(e) => updateRow(i, { description: e.target.value })}
                  />
                </td>
                <td style={{ width: 80 }}>
                  <input type="number" value={r.quantity} onChange={(e) => updateRow(i, { quantity: e.target.value })} />
                </td>
                <td style={{ width: 80 }}>
                  <input value={r.unit} onChange={(e) => updateRow(i, { unit: e.target.value })} />
                </td>
                <td style={{ width: 100 }}>
                  <input type="number" value={r.rate_paise} onChange={(e) => updateRow(i, { rate_paise: e.target.value })} />
                </td>
                <td className="right">₹{rupees(rowAmount(r))}</td>
                <td>
                  {rows.length > 1 && (
                    <button className="pk-btn secondary" type="button" onClick={() => setRows((rs) => rs.filter((_, idx) => idx !== i))}>
                      {t("cashSale.remove")}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <div style={{ marginTop: 10 }}>
          <button className="pk-btn secondary" type="button" onClick={() => setRows((rs) => [...rs, emptyRow()])}>
            {t("cashSale.addItem")}
          </button>
        </div>

        <div className="pk-field-grid" style={{ marginTop: 14 }}>
          <div className="pk-field">
            <label>{t("cashSale.cgst")} %</label>
            <input
              type="number"
              value={cgstPct}
              placeholder={String(settingsQuery.data?.default_cgst_pct ?? "")}
              onChange={(e) => setCgstPct(e.target.value)}
            />
          </div>
          <div className="pk-field">
            <label>{t("cashSale.sgst")} %</label>
            <input
              type="number"
              value={sgstPct}
              placeholder={String(settingsQuery.data?.default_sgst_pct ?? "")}
              onChange={(e) => setSgstPct(e.target.value)}
            />
          </div>
        </div>

        <table className="totals" style={{ width: 280, marginTop: 10, marginLeft: "auto" }}>
          <tbody>
            <tr>
              <td>{t("cashSale.subtotal")}</td>
              <td className="right">₹{rupees(subtotalPaise)}</td>
            </tr>
            <tr>
              <td>
                {t("cashSale.cgst")} ({effectiveCgst}%)
              </td>
              <td className="right">₹{rupees(cgstPaise)}</td>
            </tr>
            <tr>
              <td>
                {t("cashSale.sgst")} ({effectiveSgst}%)
              </td>
              <td className="right">₹{rupees(sgstPaise)}</td>
            </tr>
            <tr>
              <td>
                <b>{t("cashSale.total")}</b>
              </td>
              <td className="right">
                <b>₹{rupees(totalPaise)}</b>
              </td>
            </tr>
          </tbody>
        </table>

        {error && <div style={{ color: "var(--pk-rose)", marginTop: 8 }}>{error}</div>}
        <div style={{ marginTop: 10 }}>
          <button className="pk-btn" type="button" onClick={submit} disabled={saving}>
            {saving ? "..." : t("cashSale.saveAndPrint")}
          </button>
        </div>
        {lastSaved && (
          <div style={{ marginTop: 10, fontSize: 12.5, color: "var(--pk-text-muted)" }}>
            {t("cashSale.lastSaved", { number: lastSaved.bill_number })}
          </div>
        )}
      </div>

      <div className="pk-card">
        <div className="pk-card-title">{t("cashSale.recentBills")}</div>
        <table className="pk-table">
          <thead>
            <tr>
              <th>{t("cashSale.item")}</th>
              <th>{t("cashSale.customerName")}</th>
              <th>{t("cashSale.total")}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {(recent.data || []).slice(0, 15).map((bill) => (
              <tr key={bill.id}>
                <td>{bill.bill_number}</td>
                <td>{bill.customer_name || "-"}</td>
                <td>₹{rupees(bill.total_paise)}</td>
                <td>
                  <button className="pk-btn secondary" type="button" onClick={() => window.open(api.printUrl(`/api/cash-sales/${bill.id}/print`), "_blank")}>
                    {t("cashSale.saveAndPrint")}
                  </button>
                </td>
              </tr>
            ))}
            {(recent.data || []).length === 0 && (
              <tr>
                <td colSpan={4} style={{ color: "var(--pk-text-muted)" }}>
                  {t("cashSale.noneYet")}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
