import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { CompanyPicker } from "../components/CompanyPicker";
import { SupplierPicker } from "../components/SupplierPicker";
import { ScanBillPanel } from "../components/ScanBillPanel";
import type { ParsedBill } from "../lib/billParser";
import { currentFinancialYear, financialYearOptions } from "../utils/fiscalYear";
import type { ProductCategory } from "../api/types";

type Category = { code: string; label: string; bis_note: string | null; unit: string; group: string };
type StockInRow = {
  product_id: number | "";
  quantity: string;
  rate_paise: string;
  gst_pct: string;
  batch_no: string;
  // Set only for a row pre-filled by ScanBillPanel that OCR couldn't
  // confidently match to a real product -- shown under the dropdown so
  // the operator knows what the bill actually said while picking one by
  // hand. Never sent to the backend (save() below only maps the fields
  // the API actually accepts).
  ocrHint?: string;
};

function qty(n: number) {
  if (!n) return "—";
  return Number.isInteger(n) ? String(n) : n.toFixed(2);
}

const MONTH_LIST = ["April", "May", "June", "July", "August", "September", "October", "November", "December", "January", "February", "March"];

export default function Purchase() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [financialYear, setFinancialYear] = useState(currentFinancialYear());
  const [companyId, setCompanyId] = useState<number | "">("");
  const [selectedMonth, setSelectedMonth] = useState("April");
  const [showAddBill, setShowAddBill] = useState(false);
  const [showOpeningBalance, setShowOpeningBalance] = useState(false);
  const [showImport, setShowImport] = useState(false);

  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api.get<any[]>("/api/manufacturing-companies") });
  const suppliers = useQuery({ queryKey: ["suppliers"], queryFn: () => api.get<any[]>("/api/suppliers") });
  const productCategories = useQuery({
    queryKey: ["product-categories"],
    queryFn: () => api.get<ProductCategory[]>("/api/products/categories"),
  });

  const register = useQuery({
    queryKey: ["purchase-register", companyId, financialYear],
    queryFn: () => api.get<any>(`/api/purchases/annexure-5a?company_id=${companyId}&financial_year=${financialYear}`),
    enabled: !!companyId,
  });

  const reg = register.data;
  const categories: Category[] = reg?.categories || [];
  const dripCats = categories.filter((c) => c.group === "drip");
  const sprinklerCats = categories.filter((c) => c.group === "sprinkler");
  const month = reg?.months?.find((m: any) => m.name_en === selectedMonth);
  const monthIndex = MONTH_LIST.indexOf(selectedMonth);
  const prevMonthName = monthIndex > 0 ? MONTH_LIST[monthIndex - 1] : null;

  async function setGstrDate(field: "gstr3b_filed_on" | "gstr1_filed_on", value: string) {
    if (!companyId || !month) return;
    await api.put("/api/purchases/gstr-filing", {
      company_id: companyId,
      financial_year: financialYear,
      month: month.month,
      gstr3b_filed_on: field === "gstr3b_filed_on" ? value || null : month.gstr3b_filed_on,
      gstr1_filed_on: field === "gstr1_filed_on" ? value || null : month.gstr1_filed_on,
    });
    qc.invalidateQueries({ queryKey: ["purchase-register"] });
  }

  return (
    <div>
      <div className="pk-card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
          <div>
            <div style={{ color: "var(--pk-teal)", fontWeight: 700, fontSize: 12.5, letterSpacing: 0.03 }}>
              {t("purchase.annexureLabel", { fy: financialYear })}
            </div>
            <div className="pk-card-title" style={{ marginTop: 2 }}>
              {t("purchase.title")}
            </div>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              className="pk-btn secondary"
              type="button"
              disabled={!companyId}
              title={!companyId ? t("common.nameCompanyFirst") : undefined}
              onClick={() => setShowImport((v) => !v)}
            >
              {t("common.import")}
            </button>
            <button
              className="pk-btn secondary"
              type="button"
              disabled={!companyId}
              title={!companyId ? t("common.nameCompanyFirst") : undefined}
              onClick={() =>
                window.open(
                  api.printUrl(`/api/purchases/annexure-5a/csv?company_id=${companyId}&financial_year=${financialYear}`),
                  "_blank"
                )
              }
            >
              {t("common.export")}
            </button>
            <button className="pk-btn secondary" type="button" disabled title={t("common.notAvailable")}>
              {t("common.email")}
            </button>
          </div>
        </div>

        {showImport && companyId && (
          <ImportCsvForm
            companyId={companyId as number}
            financialYear={financialYear}
            suppliers={suppliers.data || []}
            onImported={() => {
              // Deliberately does NOT close the form -- the operator
              // needs to actually see the "N added, M skipped" result
              // before deciding whether to import another file. The
              // toggle button at the top closes it once they're done.
              qc.invalidateQueries({ queryKey: ["purchase-register"] });
              qc.invalidateQueries({ queryKey: ["stock-book"] });
              qc.invalidateQueries({ queryKey: ["purchase-batches"] });
            }}
          />
        )}

        <div className="pk-field-grid" style={{ marginTop: 14 }}>
          <CompanyPicker companies={companies.data || []} value={companyId} onChange={setCompanyId} />
          <div className="pk-field">
            <label>{t("common.financialYear")}</label>
            <select value={financialYear} onChange={(e) => setFinancialYear(e.target.value)}>
              {financialYearOptions().map((fy) => (
                <option key={fy} value={fy}>
                  {fy}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field">
            <label>{t("purchase.gstr3bFiledOn", { month: selectedMonth })}</label>
            <input type="date" value={month?.gstr3b_filed_on || ""} onChange={(e) => setGstrDate("gstr3b_filed_on", e.target.value)} disabled={!companyId} />
          </div>
          <div className="pk-field">
            <label>{t("purchase.gstr1FiledOn", { month: selectedMonth })}</label>
            <input type="date" value={month?.gstr1_filed_on || ""} onChange={(e) => setGstrDate("gstr1_filed_on", e.target.value)} disabled={!companyId} />
          </div>
        </div>
      </div>

      {!companyId ? (
        <div className="pk-card">
          <p style={{ color: "var(--pk-text-muted)" }}>{t("purchase.pickCompanyPrompt")}</p>
        </div>
      ) : (
        <>
          <div className="pk-card" style={{ padding: 0 }}>
            <div style={{ display: "flex", overflowX: "auto" }}>
              {(reg?.months || []).map((m: any) => (
                <button
                  key={m.month}
                  type="button"
                  onClick={() => setSelectedMonth(m.name_en)}
                  style={{
                    flex: "0 0 auto",
                    padding: "10px 18px",
                    border: "none",
                    borderBottom: m.name_en === selectedMonth ? "3px solid var(--pk-teal)" : "3px solid transparent",
                    background: m.name_en === selectedMonth ? "var(--pk-teal-light)" : "transparent",
                    cursor: "pointer",
                    textAlign: "center",
                  }}
                >
                  <div style={{ fontWeight: 600, fontSize: 13 }}>{m.name_en}</div>
                  <div style={{ fontSize: 11, color: m.is_nil ? "var(--pk-danger)" : "var(--pk-text-muted)" }}>
                    {m.is_nil ? t("common.nil") : "—"}
                  </div>
                </button>
              ))}
            </div>
          </div>

          {month && (
            <>
              <div
                style={{
                  background: "var(--pk-warning-bg)",
                  color: "var(--pk-warning-text)",
                  border: "1px solid #f0dcae",
                  borderRadius: 8,
                  padding: "10px 14px",
                  marginBottom: 14,
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  fontSize: 12.5,
                }}
              >
                <span>
                  <b style={{ textTransform: "uppercase", fontSize: 11, marginRight: 8 }}>{t("purchase.carryForward")}</b>
                  {month.carry_forward_text}
                </span>
                {prevMonthName && (
                  <button className="pk-btn secondary" type="button" onClick={() => setSelectedMonth(prevMonthName)}>
                    {t("purchase.seePreviousMonth")}
                  </button>
                )}
              </div>

              <div className="pk-card" style={{ overflowX: "auto" }}>
                <table className="pk-table">
                  <thead>
                    <tr>
                      <th rowSpan={2}>{t("common.srNo")}</th>
                      <th rowSpan={2}>{t("common.companyName")}</th>
                      <th rowSpan={2}>{t("common.gstNo")}</th>
                      <th rowSpan={2}>{t("common.billNo")}</th>
                      <th rowSpan={2}>{t("common.billDate")}</th>
                      <th colSpan={dripCats.length} style={{ textAlign: "center", background: "var(--pk-teal-light)" }}>
                        {t("purchase.dripComponent")}
                      </th>
                      <th colSpan={sprinklerCats.length} style={{ textAlign: "center", background: "var(--pk-info-light)" }}>
                        {t("purchase.sprinklerComponent")}
                      </th>
                    </tr>
                    <tr>
                      {categories.map((c) => (
                        <th key={c.code}>
                          {c.label}
                          {c.bis_note && (
                            <div style={{ fontWeight: 400, fontSize: 10.5, color: "var(--pk-text-muted)" }}>{c.bis_note}</div>
                          )}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    <tr style={{ background: "var(--pk-rose-light)" }}>
                      <td>—</td>
                      <td colSpan={4}>
                        {selectedMonth === "April"
                          ? t("purchase.openingBalanceStart")
                          : t("purchase.openingBalanceAsOf", { month: prevMonthName })}
                      </td>
                      {categories.map((c) => (
                        <td key={c.code}>{qty(month.opening[c.code] ?? 0)}</td>
                      ))}
                    </tr>
                    {month.is_nil ? (
                      <tr>
                        <td colSpan={5 + categories.length} style={{ textAlign: "center", fontStyle: "italic", color: "var(--pk-text-muted)" }}>
                          {t("purchase.monthNil", { month: selectedMonth })}
                        </td>
                      </tr>
                    ) : (
                      month.bills.map((b: any, i: number) => (
                        <tr key={b.id}>
                          <td>{i + 1}</td>
                          <td>{reg.company_name}</td>
                          <td>{reg.company_gstin || "-"}</td>
                          <td>{b.bill_no}</td>
                          <td>{b.bill_date}</td>
                          {categories.map((c) => (
                            <td key={c.code}>{qty(b.quantities[c.code] ?? 0)}</td>
                          ))}
                        </tr>
                      ))
                    )}
                    <tr style={{ background: "var(--pk-teal-light)", fontWeight: 700 }}>
                      <td>—</td>
                      <td colSpan={4}>{t("purchase.totalOpeningPlusReceived")}</td>
                      {categories.map((c) => (
                        <td key={c.code}>{qty(month.closing[c.code] ?? 0)}</td>
                      ))}
                    </tr>
                  </tbody>
                </table>
              </div>

              <div className="pk-card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
                  <div>
                    <div style={{ fontSize: 11, textTransform: "uppercase", color: "var(--pk-text-muted)" }}>{t("purchase.thisBillFrom")}</div>
                    <b>{reg.company_name}</b>
                  </div>
                  <div style={{ display: "flex", gap: 8 }}>
                    <button className="pk-btn" type="button" onClick={() => setShowAddBill((v) => !v)}>
                      {t("purchase.addBill")}
                    </button>
                    {selectedMonth === "April" && (
                      <button className="pk-btn secondary" type="button" onClick={() => setShowOpeningBalance((v) => !v)}>
                        {t("purchase.setOpeningBalance")}
                      </button>
                    )}
                    <button
                      className="pk-btn secondary"
                      type="button"
                      onClick={() =>
                        window.open(api.printUrl(`/api/purchases/annexure-5a/print?company_id=${companyId}&financial_year=${financialYear}`), "_blank")
                      }
                    >
                      {t("common.printPdfWholeYear")}
                    </button>
                  </div>
                </div>

                {showAddBill && (
                  <AddBillForm
                    categories={categories}
                    suppliers={suppliers.data || []}
                    productCategories={productCategories.data || []}
                    companyId={companyId as number}
                    financialYear={financialYear}
                    onSaved={() => {
                      setShowAddBill(false);
                      qc.invalidateQueries({ queryKey: ["purchase-register"] });
                      qc.invalidateQueries({ queryKey: ["stock-book"] });
                      qc.invalidateQueries({ queryKey: ["purchase-batches"] });
                    }}
                  />
                )}
                {showOpeningBalance && (
                  <OpeningBalanceForm
                    categories={categories}
                    companyId={companyId as number}
                    financialYear={financialYear}
                    current={reg.opening_balances}
                    isExplicit={reg.opening_is_explicit}
                    onSaved={() => {
                      setShowOpeningBalance(false);
                      qc.invalidateQueries({ queryKey: ["purchase-register"] });
                    }}
                  />
                )}
              </div>

              <BalanceRegister reg={reg} categories={categories} />
            </>
          )}
        </>
      )}
    </div>
  );
}

function ImportCsvForm({
  companyId,
  financialYear,
  suppliers,
  onImported,
}: {
  companyId: number;
  financialYear: string;
  suppliers: any[];
  onImported: () => void;
}) {
  const { t } = useTranslation();
  const [supplierId, setSupplierId] = useState<number | "">("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{ created: number; skipped_duplicates: number } | null>(null);

  async function submit() {
    if (!supplierId || !file) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const url = api.printUrl(
        `/api/purchases/annexure-5a/import?company_id=${companyId}&supplier_id=${supplierId}&financial_year=${financialYear}`
      );
      const res = await fetch(url, { method: "POST", body: form, credentials: "include" });
      if (!res.ok) {
        const body = await res.json().catch(() => null);
        throw new Error(body?.detail || res.statusText);
      }
      const body = await res.json();
      setResult(body);
      setFile(null);
      onImported();
    } catch (e: any) {
      setError(e.message || "Import failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="pk-card" style={{ background: "var(--pk-teal-light)", marginTop: 10 }}>
      <div className="pk-card-title" style={{ margin: 0 }}>
        {t("purchase.importTitle")}
      </div>
      <p style={{ fontSize: 12, color: "var(--pk-text-muted)", marginTop: 4 }}>{t("purchase.importHint")}</p>
      {error && (
        <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 8 }}>
          {error}
        </div>
      )}
      {result && (
        <div className="pk-checklist-item" style={{ background: "#fff", marginBottom: 8 }}>
          {t("purchase.importResult", { created: result.created, skipped: result.skipped_duplicates })}
        </div>
      )}
      <div className="pk-field-grid">
        <SupplierPicker suppliers={suppliers} value={supplierId} onChange={setSupplierId} />
        <div className="pk-field">
          <label>{t("purchase.importFile")}</label>
          <input type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files?.[0] || null)} />
        </div>
      </div>
      <button
        className="pk-btn"
        type="button"
        onClick={submit}
        disabled={!supplierId || !file || busy}
        style={{ marginTop: 8 }}
      >
        {busy ? t("purchase.importing") : t("purchase.importSubmit")}
      </button>
    </div>
  );
}

function AddBillForm({
  categories,
  suppliers,
  productCategories,
  companyId,
  financialYear,
  onSaved,
}: {
  categories: Category[];
  suppliers: any[];
  productCategories: ProductCategory[];
  companyId: number;
  financialYear: string;
  onSaved: () => void;
}) {
  const { t } = useTranslation();
  const [supplierId, setSupplierId] = useState<number | "">("");
  const [billNo, setBillNo] = useState("");
  const [billDate, setBillDate] = useState(new Date().toISOString().slice(0, 10));
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const [stockRows, setStockRows] = useState<StockInRow[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [duplicateAck, setDuplicateAck] = useState(false);
  const settingsQuery = useQuery({ queryKey: ["settings"], queryFn: () => api.get<any>("/api/settings") });

  // The same supplier filing the same bill number twice is almost always
  // a mistake (a re-scanned bill, or one already entered by hand earlier)
  // -- never blocked outright since a supplier could in principle reuse a
  // number, but flagged so the operator has to notice and acknowledge it
  // rather than silently double-posting a purchase.
  const supplierPurchases = useQuery({
    queryKey: ["purchases-by-supplier", supplierId],
    queryFn: () => api.get<any[]>(`/api/purchases?supplier_id=${supplierId}`),
    enabled: !!supplierId,
  });
  const isDuplicateBillNo =
    !!billNo.trim() &&
    (supplierPurchases.data || []).some((p) => (p.bill_no || "").trim().toLowerCase() === billNo.trim().toLowerCase());

  // The Lateral BIS-category total is never typed by hand here -- it's
  // summed straight from whatever Lateral-category product rows are
  // added below (the real 12mm/16mm/Class/LPM variants actually bought),
  // the same rule the backend enforces on save (see routers/purchases.py).
  // Every other BIS category has no such per-variant breakdown to derive
  // from, so those stay as typed numbers.
  const lateralCategoryIds = new Set(
    productCategories.filter((c) => c.component_category === "lateral").map((c) => c.id)
  );
  const productById = new Map(productCategories.flatMap((c) => c.products.map((p) => [p.id, p])));
  const nonLateralCategories = categories.filter((c) => c.code !== "lateral");
  const lateralBisCategory = categories.find((c) => c.code === "lateral");

  const lateralBreakdown = stockRows.reduce(
    (acc, row) => {
      const qty = Number(row.quantity);
      if (!row.product_id || !(qty > 0)) return acc;
      const product = productById.get(Number(row.product_id));
      if (!product || !lateralCategoryIds.has(product.category_id)) return acc;
      const family = product.size_spec.startsWith("12mm") ? "12mm" : product.size_spec.startsWith("16mm") ? "16mm" : "other";
      acc[family] = (acc[family] || 0) + qty;
      acc.total += qty;
      return acc;
    },
    { "12mm": 0, "16mm": 0, other: 0, total: 0 } as Record<string, number>
  );

  function addStockRow() {
    setStockRows([...stockRows, { product_id: "", quantity: "", rate_paise: "", gst_pct: "", batch_no: "" }]);
  }

  const productChoices = productCategories.flatMap((cat) =>
    cat.products.map((p) => ({ id: p.id, label: `${cat.name} — ${p.size_spec}` }))
  );

  function handleScanned(parsed: ParsedBill) {
    if (parsed.billNo && !billNo) setBillNo(parsed.billNo);
    if (parsed.billDate) setBillDate(parsed.billDate);
    const newRows: StockInRow[] = parsed.items.map((item) => {
      const product = item.matchedProductId ? productById.get(item.matchedProductId) : undefined;
      return {
        product_id: item.matchedProductId ?? "",
        quantity: item.quantity != null ? String(item.quantity) : "",
        rate_paise: item.ratePaise != null ? String(item.ratePaise / 100) : "",
        gst_pct: product?.gst_pct ? String(product.gst_pct) : "",
        batch_no: "",
        ocrHint: item.matchedProductId ? undefined : item.description,
      };
    });
    setStockRows([...stockRows, ...newRows]);
  }

  function updateStockRow(i: number, patch: Partial<StockInRow>) {
    setStockRows(stockRows.map((r, idx) => (idx === i ? { ...r, ...patch } : r)));
  }

  function removeStockRow(i: number) {
    setStockRows(stockRows.filter((_, idx) => idx !== i));
  }

  async function save() {
    setError(null);
    if (!supplierId) {
      setError(t("purchase.pickSupplierFirst"));
      return;
    }
    if (!billNo) {
      setError(t("purchase.enterBillNoFirst"));
      return;
    }
    if (isDuplicateBillNo && !duplicateAck) {
      setError(t("purchase.duplicateBillNoAck"));
      return;
    }
    const component_quantities: Record<string, number> = {};
    for (const c of nonLateralCategories) {
      const v = Number(quantities[c.code] || 0);
      if (v) component_quantities[c.code] = v;
    }
    // Sent as a starting value only -- the backend re-derives and
    // overrides this from the product rows below whenever this bill has
    // any Lateral-category products, so it's never double-counted or
    // stale against what's actually in the table.
    if (lateralBreakdown.total) component_quantities["lateral"] = lateralBreakdown.total;
    const items = stockRows
      .filter((r) => r.product_id && Number(r.quantity) > 0)
      .map((r) => ({
        product_id: Number(r.product_id),
        quantity: Number(r.quantity),
        rate_paise: Math.round(Number(r.rate_paise || 0) * 100),
        gst_pct: Number(r.gst_pct || 0),
        batch_no: r.batch_no || null,
      }));
    setSaving(true);
    try {
      await api.post("/api/purchases", {
        supplier_id: supplierId,
        manufacturing_company_id: companyId,
        bill_no: billNo,
        bill_date: billDate,
        financial_year: financialYear,
        items,
        component_quantities,
      });
      onSaved();
    } catch (e: any) {
      setError(e.message || t("purchase.saveBillFailed"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div style={{ marginTop: 14, borderTop: "1px solid var(--pk-border)", paddingTop: 14 }}>
      <ScanBillPanel
        products={productChoices}
        suppliers={suppliers}
        shopGstin={settingsQuery.data?.gstin}
        supplierId={supplierId}
        onParsed={handleScanned}
        onSupplierDetected={(id) => setSupplierId(id)}
      />
      <div className="pk-field-grid">
        <SupplierPicker suppliers={suppliers} value={supplierId} onChange={setSupplierId} />
        <div className="pk-field">
          <label>{t("common.billNo")}</label>
          <input
            value={billNo}
            onChange={(e) => {
              setBillNo(e.target.value);
              setDuplicateAck(false);
            }}
          />
        </div>
        <div className="pk-field">
          <label>{t("common.billDate")}</label>
          <input type="date" value={billDate} onChange={(e) => setBillDate(e.target.value)} />
        </div>
      </div>
      {isDuplicateBillNo && (
        <div
          style={{
            marginTop: 8,
            padding: "8px 10px",
            borderRadius: 6,
            background: "var(--pk-danger-light, #fde8e8)",
            fontSize: 12.5,
          }}
        >
          <div style={{ color: "var(--pk-danger)", fontWeight: 600 }}>{t("purchase.duplicateBillNoWarning")}</div>
          <label style={{ display: "flex", alignItems: "center", gap: 6, marginTop: 6, fontWeight: 400 }}>
            <input type="checkbox" checked={duplicateAck} onChange={(e) => setDuplicateAck(e.target.checked)} />
            {t("purchase.duplicateBillNoAckLabel")}
          </label>
        </div>
      )}
      <div className="pk-field-grid" style={{ marginTop: 8 }}>
        {nonLateralCategories.map((c) => (
          <div className="pk-field" key={c.code}>
            <label>
              {c.label} ({c.unit})
            </label>
            <input
              type="number"
              value={quantities[c.code] || ""}
              onChange={(e) => setQuantities({ ...quantities, [c.code]: e.target.value })}
            />
          </div>
        ))}
        {lateralBisCategory && (
          <div className="pk-field">
            <label>
              {lateralBisCategory.label} ({lateralBisCategory.unit})
            </label>
            <div
              style={{
                padding: "8px 10px",
                borderRadius: 6,
                background: "var(--pk-teal-light)",
                fontSize: 12.5,
                lineHeight: 1.5,
              }}
            >
              {lateralBreakdown.total ? (
                <>
                  <b>{t("purchase.lateralTotal", { total: lateralBreakdown.total })}</b>
                  <div style={{ color: "var(--pk-text-muted)" }}>
                    {t("purchase.lateralBreakdown12", { qty: lateralBreakdown["12mm"] })}
                    {" · "}
                    {t("purchase.lateralBreakdown16", { qty: lateralBreakdown["16mm"] })}
                    {lateralBreakdown.other > 0 && (
                      <>
                        {" · "}
                        {t("purchase.lateralBreakdownOther", { qty: lateralBreakdown.other })}
                      </>
                    )}
                  </div>
                </>
              ) : (
                <span style={{ color: "var(--pk-text-muted)" }}>{t("purchase.lateralFromProductsHint")}</span>
              )}
            </div>
          </div>
        )}
      </div>

      <div style={{ marginTop: 16 }}>
        <div className="pk-card-title" style={{ marginBottom: 6 }}>
          {t("purchase.productsAndBatchNumbers")}
        </div>
        <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginBottom: 8 }}>
          {t("purchase.productsAndBatchNumbersHint")}
        </div>
        {stockRows.length > 0 && (
          <table className="pk-table">
            <thead>
              <tr>
                <th>{t("common.product")}</th>
                <th>{t("common.qty")}</th>
                <th>{t("common.rate")}</th>
                <th>{t("purchase.gstPct")}</th>
                <th>{t("common.batchNo")}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {stockRows.map((row, i) => (
                <tr key={i}>
                  <td>
                    <select
                      value={row.product_id}
                      onChange={(e) => {
                        const productId = e.target.value ? Number(e.target.value) : "";
                        const patch: Partial<StockInRow> = { product_id: productId };
                        // Suggest the product's own purchase GST% -- only
                        // when the operator hasn't already typed one in,
                        // so picking a product never clobbers a manual edit.
                        if (productId && !row.gst_pct) {
                          const product = productCategories.flatMap((cat) => cat.products).find((p) => p.id === productId);
                          if (product && product.gst_pct) patch.gst_pct = String(product.gst_pct);
                        }
                        updateStockRow(i, patch);
                      }}
                    >
                      <option value="">--</option>
                      {productCategories.map((cat) => (
                        <optgroup key={cat.id} label={cat.name}>
                          {cat.products.map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.size_spec}
                            </option>
                          ))}
                        </optgroup>
                      ))}
                    </select>
                    {row.ocrHint && !row.product_id && (
                      <div style={{ fontSize: 10.5, color: "var(--pk-text-muted)", marginTop: 2 }}>
                        {t("scanBill.ocrRead", { text: row.ocrHint })}
                      </div>
                    )}
                  </td>
                  <td>
                    <input
                      type="number"
                      value={row.quantity}
                      onChange={(e) => updateStockRow(i, { quantity: e.target.value })}
                      style={{ width: 70 }}
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      value={row.rate_paise}
                      onChange={(e) => updateStockRow(i, { rate_paise: e.target.value })}
                      style={{ width: 80 }}
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      value={row.gst_pct}
                      onChange={(e) => updateStockRow(i, { gst_pct: e.target.value })}
                      style={{ width: 60 }}
                    />
                  </td>
                  <td>
                    <input
                      value={row.batch_no}
                      onChange={(e) => updateStockRow(i, { batch_no: e.target.value })}
                      style={{ width: 110 }}
                      placeholder={t("purchase.batchPlaceholder")}
                    />
                  </td>
                  <td>
                    <button className="pk-btn danger" type="button" onClick={() => removeStockRow(i)}>
                      ×
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <button className="pk-btn secondary" type="button" onClick={addStockRow} style={{ marginTop: 6 }}>
          {t("purchase.addProduct")}
        </button>
      </div>

      {error && (
        <div style={{ color: "var(--pk-danger)", fontSize: 12.5, marginTop: 10 }}>{error}</div>
      )}
      <button className="pk-btn" style={{ marginTop: 14 }} onClick={save} disabled={saving}>
        {saving ? t("common.saving") : t("purchase.saveBill")}
      </button>
    </div>
  );
}

function OpeningBalanceForm({
  categories,
  companyId,
  financialYear,
  current,
  isExplicit,
  onSaved,
}: {
  categories: Category[];
  companyId: number;
  financialYear: string;
  current: Record<string, number>;
  isExplicit: boolean;
  onSaved: () => void;
}) {
  const { t } = useTranslation();
  const [values, setValues] = useState<Record<string, string>>(
    Object.fromEntries(categories.map((c) => [c.code, String(current[c.code] ?? 0)]))
  );

  async function save() {
    const quantities: Record<string, number> = {};
    for (const c of categories) quantities[c.code] = Number(values[c.code] || 0);
    await api.put("/api/purchases/opening-balance", { company_id: companyId, financial_year: financialYear, quantities });
    onSaved();
  }

  return (
    <div style={{ marginTop: 14, borderTop: "1px solid var(--pk-border)", paddingTop: 14 }}>
      {!isExplicit && <p style={{ fontSize: 12.5, color: "var(--pk-text-muted)" }}>{t("purchase.openingNotExplicit")}</p>}
      <div className="pk-field-grid">
        {categories.map((c) => (
          <div className="pk-field" key={c.code}>
            <label>
              {c.label} ({c.unit})
            </label>
            <input type="number" value={values[c.code]} onChange={(e) => setValues({ ...values, [c.code]: e.target.value })} />
          </div>
        ))}
      </div>
      <button className="pk-btn" style={{ marginTop: 10 }} onClick={save}>
        {t("purchase.saveOpeningBalance")}
      </button>
    </div>
  );
}

function BalanceRegister({ reg, categories }: { reg: any; categories: Category[] }) {
  const { t } = useTranslation();
  return (
    <div className="pk-card" style={{ overflowX: "auto" }}>
      <div className="pk-card-title">{t("purchase.balanceRegisterTitle", { fy: reg.financial_year })}</div>
      <table className="pk-table">
        <thead>
          <tr>
            <th>{t("common.month")}</th>
            <th>{t("purchase.bills")}</th>
            {categories.map((c) => (
              <th key={c.code}>{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {reg.months.map((m: any) => (
            <tr key={m.month}>
              <td>{m.name_en}</td>
              <td style={{ color: m.is_nil ? "var(--pk-danger)" : "inherit" }}>{m.is_nil ? t("common.nil") : m.bills.length}</td>
              {categories.map((c) => (
                <td key={c.code}>{qty(m.closing[c.code] ?? 0)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>

      <div style={{ marginTop: 16, borderLeft: "3px solid var(--pk-teal)", paddingLeft: 12 }}>
        <div style={{ fontWeight: 700, fontSize: 12, color: "var(--pk-teal)", textTransform: "uppercase", marginBottom: 6 }}>
          {t("purchase.howItAddsUp")}
        </div>
        <p style={{ fontSize: 12.5, margin: "0 0 8px" }}>{t("purchase.howItAddsUp1")}</p>
        <p style={{ fontSize: 12.5, margin: "0 0 8px" }}>{t("purchase.howItAddsUp2")}</p>
        <p style={{ fontSize: 12.5, margin: "0 0 8px" }}>{t("purchase.howItAddsUp3")}</p>
        <p style={{ fontSize: 12.5, margin: 0 }}>{t("purchase.howItAddsUp4")}</p>
      </div>
    </div>
  );
}
