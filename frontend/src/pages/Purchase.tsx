import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { currentFinancialYear, financialYearOptions } from "../utils/fiscalYear";
import type { ProductCategory } from "../api/types";

type Category = { code: string; label: string; bis_note: string | null; unit: string; group: string };
type StockInRow = { product_id: number | ""; quantity: string; rate_paise: string; gst_pct: string; batch_no: string };

function qty(n: number) {
  if (!n) return "—";
  return Number.isInteger(n) ? String(n) : n.toFixed(2);
}

const MONTH_LIST = ["April", "May", "June", "July", "August", "September", "October", "November", "December", "January", "February", "March"];

export default function Purchase() {
  const qc = useQueryClient();
  const [financialYear, setFinancialYear] = useState(currentFinancialYear());
  const [companyId, setCompanyId] = useState<number | "">("");
  const [selectedMonth, setSelectedMonth] = useState("April");
  const [showAddBill, setShowAddBill] = useState(false);
  const [showOpeningBalance, setShowOpeningBalance] = useState(false);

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
              ANNEXURE 5 (A) · FY {financialYear}
            </div>
            <div className="pk-card-title" style={{ marginTop: 2 }}>
              Micro-irrigation components received from the company, month by month
            </div>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button className="pk-btn secondary" type="button" disabled title="Not available in this build">
              Import
            </button>
            <button className="pk-btn secondary" type="button" disabled title="Not available in this build">
              Export
            </button>
            <button className="pk-btn secondary" type="button" disabled title="Not available in this build">
              Email
            </button>
          </div>
        </div>
        <div className="pk-field-grid" style={{ marginTop: 14 }}>
          <div className="pk-field">
            <label>Authorised Company</label>
            <select value={companyId} onChange={(e) => setCompanyId(e.target.value ? Number(e.target.value) : "")}>
              <option value="">Name a company in Scheme Settings first</option>
              {(companies.data || []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field">
            <label>Financial Year</label>
            <select value={financialYear} onChange={(e) => setFinancialYear(e.target.value)}>
              {financialYearOptions().map((fy) => (
                <option key={fy} value={fy}>
                  {fy}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field">
            <label>GSTR-3B filed on ({selectedMonth})</label>
            <input type="date" value={month?.gstr3b_filed_on || ""} onChange={(e) => setGstrDate("gstr3b_filed_on", e.target.value)} disabled={!companyId} />
          </div>
          <div className="pk-field">
            <label>GSTR-1 filed on ({selectedMonth})</label>
            <input type="date" value={month?.gstr1_filed_on || ""} onChange={(e) => setGstrDate("gstr1_filed_on", e.target.value)} disabled={!companyId} />
          </div>
        </div>
      </div>

      {!companyId ? (
        <div className="pk-card">
          <p style={{ color: "var(--pk-text-muted)" }}>Pick an Authorised Company above to see its register.</p>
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
                    background: m.name_en === selectedMonth ? "#e8f7f2" : "transparent",
                    cursor: "pointer",
                    textAlign: "center",
                  }}
                >
                  <div style={{ fontWeight: 600, fontSize: 13 }}>{m.name_en}</div>
                  <div style={{ fontSize: 11, color: m.is_nil ? "var(--pk-danger)" : "var(--pk-text-muted)" }}>
                    {m.is_nil ? "Nil" : "—"}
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
                  border: "1px solid #f0dcc0",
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
                  <b style={{ textTransform: "uppercase", fontSize: 11, marginRight: 8 }}>Carry-forward</b>
                  {month.carry_forward_text}
                </span>
                {prevMonthName && (
                  <button className="pk-btn secondary" type="button" onClick={() => setSelectedMonth(prevMonthName)}>
                    See the previous month
                  </button>
                )}
              </div>

              <div className="pk-card" style={{ overflowX: "auto" }}>
                <table className="pk-table">
                  <thead>
                    <tr>
                      <th rowSpan={2}>Sr. no.</th>
                      <th rowSpan={2}>Company name</th>
                      <th rowSpan={2}>GST no.</th>
                      <th rowSpan={2}>Bill no.</th>
                      <th rowSpan={2}>Bill date</th>
                      <th colSpan={dripCats.length} style={{ textAlign: "center", background: "#e8f7f2" }}>
                        Drip irrigation component
                      </th>
                      <th colSpan={sprinklerCats.length} style={{ textAlign: "center", background: "#e6eefb" }}>
                        Sprinkler irrigation component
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
                    <tr style={{ background: "#fdeeee" }}>
                      <td>—</td>
                      <td colSpan={4}>
                        Opening balance {selectedMonth === "April" ? "(start of year)" : `(as at end of ${prevMonthName})`}
                      </td>
                      {categories.map((c) => (
                        <td key={c.code}>{qty(month.opening[c.code] ?? 0)}</td>
                      ))}
                    </tr>
                    {month.is_nil ? (
                      <tr>
                        <td colSpan={5 + categories.length} style={{ textAlign: "center", fontStyle: "italic", color: "var(--pk-text-muted)" }}>
                          {selectedMonth} — nil. Nothing was received this month.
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
                    <tr style={{ background: "#e8f7f2", fontWeight: 700 }}>
                      <td>—</td>
                      <td colSpan={4}>Total (opening balance + received this month)</td>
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
                    <div style={{ fontSize: 11, textTransform: "uppercase", color: "var(--pk-text-muted)" }}>This bill is from</div>
                    <b>{reg.company_name}</b>
                  </div>
                  <div style={{ display: "flex", gap: 8 }}>
                    <button className="pk-btn" type="button" onClick={() => setShowAddBill((v) => !v)}>
                      + Add a bill
                    </button>
                    {selectedMonth === "April" && (
                      <button className="pk-btn secondary" type="button" onClick={() => setShowOpeningBalance((v) => !v)}>
                        Set opening balance
                      </button>
                    )}
                    <button className="pk-btn secondary" type="button" disabled title="Not available in this build">
                      Print the form
                    </button>
                    <button className="pk-btn secondary" type="button" disabled title="Not available in this build">
                      PDF — this month
                    </button>
                    <button className="pk-btn secondary" type="button" disabled title="Not available in this build">
                      PDF — whole year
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
  const [supplierId, setSupplierId] = useState<number | "">("");
  const [billNo, setBillNo] = useState("");
  const [billDate, setBillDate] = useState(new Date().toISOString().slice(0, 10));
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const [stockRows, setStockRows] = useState<StockInRow[]>([]);

  function addStockRow() {
    setStockRows([...stockRows, { product_id: "", quantity: "", rate_paise: "", gst_pct: "", batch_no: "" }]);
  }

  function updateStockRow(i: number, patch: Partial<StockInRow>) {
    setStockRows(stockRows.map((r, idx) => (idx === i ? { ...r, ...patch } : r)));
  }

  function removeStockRow(i: number) {
    setStockRows(stockRows.filter((_, idx) => idx !== i));
  }

  async function save() {
    if (!supplierId || !billNo) return;
    const component_quantities: Record<string, number> = {};
    for (const c of categories) {
      const v = Number(quantities[c.code] || 0);
      if (v) component_quantities[c.code] = v;
    }
    const items = stockRows
      .filter((r) => r.product_id && Number(r.quantity) > 0)
      .map((r) => ({
        product_id: Number(r.product_id),
        quantity: Number(r.quantity),
        rate_paise: Math.round(Number(r.rate_paise || 0) * 100),
        gst_pct: Number(r.gst_pct || 0),
        batch_no: r.batch_no || null,
      }));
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
  }

  return (
    <div style={{ marginTop: 14, borderTop: "1px solid var(--pk-border)", paddingTop: 14 }}>
      <div className="pk-field-grid">
        <div className="pk-field">
          <label>Supplier</label>
          <select value={supplierId} onChange={(e) => setSupplierId(Number(e.target.value))}>
            <option value="">--</option>
            {suppliers.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </div>
        <div className="pk-field">
          <label>Bill no.</label>
          <input value={billNo} onChange={(e) => setBillNo(e.target.value)} />
        </div>
        <div className="pk-field">
          <label>Bill date</label>
          <input type="date" value={billDate} onChange={(e) => setBillDate(e.target.value)} />
        </div>
      </div>
      <div className="pk-field-grid" style={{ marginTop: 8 }}>
        {categories.map((c) => (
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
      </div>

      <div style={{ marginTop: 16 }}>
        <div className="pk-card-title" style={{ marginBottom: 6 }}>
          Products &amp; Batch Numbers
        </div>
        <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginBottom: 8 }}>
          Optional — records this bill's stock-in against the shop's own priced catalog (for the Current Stock /
          Low Stock widgets), and the batch number entered here becomes pickable later on a Tax Invoice line.
        </div>
        {stockRows.length > 0 && (
          <table className="pk-table">
            <thead>
              <tr>
                <th>Product</th>
                <th>Qty</th>
                <th>Rate</th>
                <th>GST %</th>
                <th>Batch No.</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {stockRows.map((row, i) => (
                <tr key={i}>
                  <td>
                    <select
                      value={row.product_id}
                      onChange={(e) => updateStockRow(i, { product_id: e.target.value ? Number(e.target.value) : "" })}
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
                      placeholder="e.g. B-2026-014"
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
          + Add product
        </button>
      </div>

      <button className="pk-btn" style={{ marginTop: 14 }} onClick={save}>
        Save bill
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
      {!isExplicit && (
        <p style={{ fontSize: 12.5, color: "var(--pk-text-muted)" }}>
          Nothing typed yet — the values below are carried from the previous financial year's closing balance.
        </p>
      )}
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
        Save opening balance
      </button>
    </div>
  );
}

function BalanceRegister({ reg, categories }: { reg: any; categories: Category[] }) {
  return (
    <div className="pk-card" style={{ overflowX: "auto" }}>
      <div className="pk-card-title">Balance register — {reg.financial_year}</div>
      <table className="pk-table">
        <thead>
          <tr>
            <th>Month</th>
            <th>Bills</th>
            {categories.map((c) => (
              <th key={c.code}>{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {reg.months.map((m: any) => (
            <tr key={m.month}>
              <td>{m.name_en}</td>
              <td style={{ color: m.is_nil ? "var(--pk-danger)" : "inherit" }}>{m.is_nil ? "Nil" : m.bills.length}</td>
              {categories.map((c) => (
                <td key={c.code}>{qty(m.closing[c.code] ?? 0)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>

      <div style={{ marginTop: 16, borderLeft: "3px solid var(--pk-teal)", paddingLeft: 12 }}>
        <div style={{ fontWeight: 700, fontSize: 12, color: "var(--pk-teal)", textTransform: "uppercase", marginBottom: 6 }}>
          How it adds up
        </div>
        <p style={{ fontSize: 12.5, margin: "0 0 8px" }}>
          The month's total is the opening balance plus everything received that month — the opening balance sits
          inside the form's own sum, so the total line is the closing balance, not the month's receipts.
        </p>
        <p style={{ fontSize: 12.5, margin: "0 0 8px" }}>
          Each month opens where the month before closed. Only April's opening balance is typed; correcting a bill in
          any month moves every balance after it.
        </p>
        <p style={{ fontSize: 12.5, margin: "0 0 8px" }}>
          A sheet has no last row: past the twelve the form rules, the sheet grows a row for each bill and the total
          still counts every one.
        </p>
        <p style={{ fontSize: 12.5, margin: 0 }}>
          A month with no bills is filed as nil, and still shows a total — nothing came in, and everything that was
          there is still there.
        </p>
      </div>
    </div>
  );
}
