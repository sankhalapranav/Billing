import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { CashSale, District, ProductCategory, Taluka, Village } from "../api/types";

type Row = {
  mode: "product" | "custom";
  product_id: number | null;
  description: string;
  quantity: string;
  unit: string;
  rate_paise: string; // Inclusive of GST.
  gst_pct: string;
};

function emptyRow(): Row {
  return { mode: "custom", product_id: null, description: "", quantity: "1", unit: "No.", rate_paise: "", gst_pct: "" };
}

// Walk-in, pay-now-take-now billing for miscellaneous products -- the
// Quotation/Tax Invoice pipeline below is for farmers/schemes and keeps
// a running balance, neither of which applies to a counter sale that's
// paid in full and handed over on the spot. A line can be picked from
// the regular Products catalog (moves stock, see
// stock_engine.post_cash_sale_stock_out) or typed free-text for a one-off
// item that was never worth cataloguing.
//
// Rate is GST-INCLUSIVE here (the brief's own explicit requirement --
// this used to be exclusive-of-GST with one flat bill-level CGST/SGST%,
// which app/routers/cash_sales.py's gst_inclusive=False path still
// supports for any caller that explicitly asks for it, but this screen
// never does anymore): taxable value and the GST split are backed OUT
// of the typed rate, never added on top.
export default function CashSalePage() {
  const { t } = useTranslation();
  const categories = useQuery({
    queryKey: ["product-categories"],
    queryFn: () => api.get<ProductCategory[]>("/api/products/categories"),
  });
  const recent = useQuery({ queryKey: ["cash-sales"], queryFn: () => api.get<CashSale[]>("/api/cash-sales") });
  const districts = useQuery({ queryKey: ["districts"], queryFn: () => api.get<District[]>("/api/locations/districts") });

  const [customerName, setCustomerName] = useState("");
  const [customerMobile, setCustomerMobile] = useState("");
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [paymentMode, setPaymentMode] = useState("Cash");
  const [districtId, setDistrictId] = useState<number | null>(null);
  const [talukaId, setTalukaId] = useState<number | null>(null);
  const [villageId, setVillageId] = useState<number | null>(null);
  const [isInterstate, setIsInterstate] = useState(false);
  const [igstPct, setIgstPct] = useState("");
  const [rows, setRows] = useState<Row[]>([emptyRow()]);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [lastSaved, setLastSaved] = useState<CashSale | null>(null);
  const [recentSearch, setRecentSearch] = useState("");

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
      // Suggest the product's own GST% -- only when the row doesn't
      // already have one typed in, same "never clobber a manual edit"
      // rule Purchase.tsx's own product picker follows.
      gst_pct: rows[i].gst_pct || (product.gst_pct ? String(product.gst_pct) : ""),
    });
  }

  function rowAmountPaise(r: Row): number {
    const qty = parseFloat(r.quantity) || 0;
    const rate = Math.round((parseFloat(r.rate_paise) || 0) * 100);
    return qty * rate;
  }

  // Mirrors app/routers/cash_sales.py's create_cash_sale exactly, so
  // the live preview here never disagrees with what's actually saved.
  function rowBreakdown(r: Row) {
    const amount = rowAmountPaise(r);
    const gstPct = parseFloat(r.gst_pct) || 0;
    const taxable = gstPct ? Math.round(amount / (1 + gstPct / 100)) : amount;
    return { amount, taxable, gst: amount - taxable };
  }

  const subtotalPaise = rows.reduce((sum, r) => sum + rowAmountPaise(r), 0);
  const taxableTotalPaise = rows.reduce((sum, r) => sum + rowBreakdown(r).taxable, 0);
  const gstTotalPaise = subtotalPaise - taxableTotalPaise;
  const cgstPaise = isInterstate ? 0 : Math.floor(gstTotalPaise / 2);
  const sgstPaise = isInterstate ? 0 : gstTotalPaise - cgstPaise;
  const igstPaise = isInterstate ? gstTotalPaise : 0;
  const totalPaise = subtotalPaise; // Inclusive: nothing added on top.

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
    // A custom (not-from-Products) line has no product.gst_pct to fall
    // back on, so the brief's "custom items require an applicable GST
    // selection" is enforced here, not silently defaulted to 0.
    const missingGst = validRows.find((r) => r.mode === "custom" && r.gst_pct.trim() === "");
    if (missingGst) {
      setError(t("cashSale.customItemNeedsGst"));
      return;
    }
    setSaving(true);
    try {
      const created = await api.post<CashSale>(
        "/api/cash-sales",
        {
          date,
          customer_name: customerName || null,
          customer_mobile: customerMobile || null,
          village_id: villageId,
          payment_mode: paymentMode,
          gst_inclusive: true,
          is_interstate: isInterstate,
          igst_pct: isInterstate && igstPct !== "" ? Number(igstPct) : undefined,
          items: validRows.map((r, i) => ({
            product_id: r.product_id,
            description: r.description,
            quantity: parseFloat(r.quantity) || 0,
            unit: r.unit,
            rate_paise: Math.round((parseFloat(r.rate_paise) || 0) * 100),
            gst_pct: r.gst_pct !== "" ? Number(r.gst_pct) : null,
            sort_order: i,
          })),
        },
        { queueOffline: true, isCreate: true, label: `Cash bill: ${customerName || "walk-in"}` }
      );
      setLastSaved(created);
      setCustomerName("");
      setCustomerMobile("");
      setDistrictId(null);
      setTalukaId(null);
      setVillageId(null);
      setPaymentMode("Cash");
      setIsInterstate(false);
      setIgstPct("");
      setRows([emptyRow()]);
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

  const recentFiltered = (recent.data || []).filter((bill) => {
    if (!recentSearch.trim()) return true;
    const q = recentSearch.trim().toLowerCase();
    return (
      bill.bill_number.toLowerCase().includes(q) ||
      (bill.customer_name || "").toLowerCase().includes(q) ||
      (bill.village || "").toLowerCase().includes(q)
    );
  });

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
          <div className="pk-field">
            <label>{t("cashSale.date")}</label>
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>{t("cashSale.paymentMode")}</label>
            <select value={paymentMode} onChange={(e) => setPaymentMode(e.target.value)}>
              <option>Cash</option>
              <option>UPI</option>
              <option>Card</option>
              <option>Bank Transfer</option>
            </select>
          </div>
          <div className="pk-field">
            <label>{t("farmer.district")}</label>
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
          <div className="pk-field">
            <label>{t("farmer.taluka")}</label>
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
          <div className="pk-field">
            <label>{t("cashSale.village")}</label>
            <select value={villageId ?? ""} disabled={!talukaId} onChange={(e) => setVillageId(e.target.value ? Number(e.target.value) : null)}>
              <option value="">--</option>
              {(villages.data || []).map((v) => (
                <option key={v.id} value={v.id}>
                  {v.name_en}
                </option>
              ))}
            </select>
          </div>
        </div>

        <label style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 12, fontSize: 13 }}>
          <input type="checkbox" checked={isInterstate} onChange={(e) => setIsInterstate(e.target.checked)} />
          {t("cashSale.interstate")}
        </label>
        {isInterstate && (
          <div className="pk-field" style={{ maxWidth: 200, marginTop: 8 }}>
            <label>{t("cashSale.igst")} %</label>
            <input type="number" value={igstPct} onChange={(e) => setIgstPct(e.target.value)} placeholder="e.g. 18" />
          </div>
        )}

        <table className="pk-table" style={{ marginTop: 12 }}>
          <thead>
            <tr>
              <th>{t("cashSale.item")}</th>
              <th>{t("cashSale.description")}</th>
              <th>{t("cashSale.quantity")}</th>
              <th>{t("cashSale.unit")}</th>
              <th>{t("cashSale.rateInclusive")}</th>
              <th>{t("cashSale.gstRate")}</th>
              <th>{t("cashSale.amount")}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                <td data-label={t("cashSale.item")}>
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
                <td data-label={t("cashSale.description")}>
                  <input
                    value={r.description}
                    disabled={r.mode === "product" && !!r.product_id}
                    onChange={(e) => updateRow(i, { description: e.target.value })}
                  />
                </td>
                <td data-label={t("cashSale.quantity")} style={{ width: 80 }}>
                  <input type="number" value={r.quantity} onChange={(e) => updateRow(i, { quantity: e.target.value })} />
                </td>
                <td data-label={t("cashSale.unit")} style={{ width: 80 }}>
                  <input value={r.unit} onChange={(e) => updateRow(i, { unit: e.target.value })} />
                </td>
                <td data-label={t("cashSale.rateInclusive")} style={{ width: 110 }}>
                  <input type="number" value={r.rate_paise} onChange={(e) => updateRow(i, { rate_paise: e.target.value })} />
                </td>
                <td data-label={t("cashSale.gstRate")} style={{ width: 90 }}>
                  <input
                    type="number"
                    value={r.gst_pct}
                    placeholder={r.mode === "custom" ? t("cashSale.required") : "0"}
                    onChange={(e) => updateRow(i, { gst_pct: e.target.value })}
                  />
                </td>
                <td className="right" data-label={t("cashSale.amount")}>
                  ₹{rupees(rowAmountPaise(r))}
                </td>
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

        <table className="totals" style={{ width: 300, marginTop: 14, marginLeft: "auto" }}>
          <tbody>
            <tr>
              <td>{t("cashSale.taxableValue")}</td>
              <td className="right">₹{rupees(taxableTotalPaise)}</td>
            </tr>
            {isInterstate ? (
              <tr>
                <td>{t("cashSale.igst")}</td>
                <td className="right">₹{rupees(igstPaise)}</td>
              </tr>
            ) : (
              <>
                <tr>
                  <td>{t("cashSale.cgst")}</td>
                  <td className="right">₹{rupees(cgstPaise)}</td>
                </tr>
                <tr>
                  <td>{t("cashSale.sgst")}</td>
                  <td className="right">₹{rupees(sgstPaise)}</td>
                </tr>
              </>
            )}
            <tr>
              <td>
                <b>{t("cashSale.total")}</b> <span style={{ fontWeight: 400, fontSize: 11, color: "var(--pk-text-muted)" }}>({t("cashSale.inclusiveOfGst")})</span>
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
        <input
          className="pk-search"
          style={{ marginBottom: 10, maxWidth: 320 }}
          placeholder={t("common.search") + "..."}
          value={recentSearch}
          onChange={(e) => setRecentSearch(e.target.value)}
        />
        <table className="pk-table">
          <thead>
            <tr>
              <th>{t("cashSale.item")}</th>
              <th>{t("cashSale.customerName")}</th>
              <th>{t("cashSale.village")}</th>
              <th>{t("cashSale.date")}</th>
              <th>{t("cashSale.total")}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {recentFiltered.slice(0, 25).map((bill) => (
              <tr key={bill.id}>
                <td data-label={t("cashSale.item")}>{bill.bill_number}</td>
                <td data-label={t("cashSale.customerName")}>{bill.customer_name || "-"}</td>
                <td data-label={t("cashSale.village")}>{bill.village || "-"}</td>
                <td data-label={t("cashSale.date")}>{bill.date}</td>
                <td data-label={t("cashSale.total")}>₹{rupees(bill.total_paise)}</td>
                <td>
                  <button className="pk-btn secondary" type="button" onClick={() => window.open(api.printUrl(`/api/cash-sales/${bill.id}/print`), "_blank")}>
                    {t("cashSale.saveAndPrint")}
                  </button>
                </td>
              </tr>
            ))}
            {recentFiltered.length === 0 && (
              <tr>
                <td colSpan={6} style={{ color: "var(--pk-text-muted)" }}>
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
