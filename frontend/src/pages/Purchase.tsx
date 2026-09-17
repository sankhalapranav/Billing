import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Product, ProductCategory } from "../api/types";
import { currentFinancialYear, financialYearOptions } from "../utils/fiscalYear";

function qty(n: number) {
  return Number.isInteger(n) ? String(n) : n.toFixed(2);
}

export default function Purchase() {
  const qc = useQueryClient();
  const [financialYear, setFinancialYear] = useState(currentFinancialYear());
  const [companyId, setCompanyId] = useState<number | "">("");

  const suppliers = useQuery({ queryKey: ["suppliers"], queryFn: () => api.get<any[]>("/api/suppliers") });
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api.get<any[]>("/api/manufacturing-companies") });
  const categories = useQuery({ queryKey: ["product-categories"], queryFn: () => api.get<ProductCategory[]>("/api/products/categories") });

  const registerKey = ["purchase-register", financialYear, companyId];
  const register = useQuery({
    queryKey: registerKey,
    queryFn: () =>
      api.get<any>(`/api/purchases/annexure-5a?financial_year=${financialYear}${companyId ? `&company_id=${companyId}` : ""}`),
  });

  const [supplierId, setSupplierId] = useState<number | "">("");
  const [billCompanyId, setBillCompanyId] = useState<number | "">("");
  const [billNo, setBillNo] = useState("");
  const [billDate, setBillDate] = useState(new Date().toISOString().slice(0, 10));
  const [productId, setProductId] = useState<number | "">("");
  const [quantity, setQuantity] = useState(0);
  const [rate, setRate] = useState(0);

  async function submit() {
    if (!supplierId || !billNo || !productId) return;
    await api.post("/api/purchases", {
      supplier_id: supplierId,
      manufacturing_company_id: billCompanyId || null,
      bill_no: billNo,
      bill_date: billDate,
      financial_year: financialYear,
      items: [{ product_id: productId, quantity, rate_paise: Math.round(rate * 100), gst_pct: 12 }],
    });
    setBillNo("");
    setQuantity(0);
    qc.invalidateQueries({ queryKey: ["purchase-register"] });
    qc.invalidateQueries({ queryKey: ["stock"] });
    qc.invalidateQueries({ queryKey: ["stock-book"] });
  }

  async function saveOpeningBalance(pid: number, value: number) {
    await api.put("/api/purchases/opening-balance", { product_id: pid, financial_year: financialYear, quantity: value });
    qc.invalidateQueries({ queryKey: ["purchase-register"] });
  }

  const allProducts: Product[] = (categories.data || []).flatMap((c) => c.products);
  const reg = register.data;
  const products: { id: number; label: string; unit: string }[] = reg?.products || [];

  return (
    <div>
      <div className="pk-card">
        <div className="pk-card-title">Annexure 5(A) — Micro-irrigation components received, month by month</div>
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>Authorised Company</label>
            <select value={companyId} onChange={(e) => setCompanyId(e.target.value ? Number(e.target.value) : "")}>
              <option value="">All companies</option>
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
        </div>
      </div>

      <div className="pk-card">
        <div className="pk-card-title">Record a purchase (goods in)</div>
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>Supplier</label>
            <select value={supplierId} onChange={(e) => setSupplierId(Number(e.target.value))}>
              <option value="">--</option>
              {(suppliers.data || []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field">
            <label>This bill is from (company)</label>
            <select value={billCompanyId} onChange={(e) => setBillCompanyId(e.target.value ? Number(e.target.value) : "")}>
              <option value="">--</option>
              {(companies.data || []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field">
            <label>Bill No.</label>
            <input value={billNo} onChange={(e) => setBillNo(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>Bill Date</label>
            <input type="date" value={billDate} onChange={(e) => setBillDate(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>Product</label>
            <select value={productId} onChange={(e) => setProductId(Number(e.target.value))}>
              <option value="">--</option>
              {allProducts.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.size_spec}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field">
            <label>Quantity</label>
            <input type="number" value={quantity} onChange={(e) => setQuantity(Number(e.target.value))} />
          </div>
          <div className="pk-field">
            <label>Rate</label>
            <input type="number" value={rate} onChange={(e) => setRate(Number(e.target.value))} />
          </div>
        </div>
        <button className="pk-btn" style={{ marginTop: 10 }} onClick={submit}>
          + Add a bill
        </button>
      </div>

      {reg && products.length > 0 && (
        <div className="pk-card">
          <div className="pk-card-title">Opening balance — {financialYear}</div>
          <p style={{ fontSize: 12.5, color: "var(--pk-muted)", marginTop: -6 }}>
            April's opening balance is the one figure of the year that is entered — every later month is carried from
            the month before it.
          </p>
          <table className="pk-table">
            <thead>
              <tr>
                <th>Product</th>
                <th>Opening balance</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {products.map((p) => (
                <OpeningBalanceRow
                  key={p.id}
                  product={p}
                  value={reg.opening_balances[String(p.id)] ?? 0}
                  isExplicit={reg.opening_is_explicit[String(p.id)]}
                  onSave={(v) => saveOpeningBalance(p.id, v)}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}

      {reg && (
        <div className="pk-card">
          <div className="pk-card-title">Balance register — {financialYear}</div>
          {products.length === 0 ? (
            <p style={{ color: "var(--pk-muted)" }}>Nothing has come in yet under this filter this year.</p>
          ) : (
            reg.months.map((m: any) => (
              <div key={m.month} style={{ marginBottom: 16 }}>
                <div style={{ fontWeight: 600, fontSize: 12.5, display: "flex", justifyContent: "space-between" }}>
                  <span>
                    {m.name_en} {m.calendar_year}
                  </span>
                  {m.is_nil && <span style={{ color: "var(--pk-muted)" }}>Nil</span>}
                </div>
                {!m.is_nil && (
                  <table className="pk-table">
                    <thead>
                      <tr>
                        <th>Bill No.</th>
                        <th>Date</th>
                        <th>Company</th>
                        {products.map((p) => (
                          <th key={p.id}>{p.label}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {m.bills.map((b: any) => (
                        <tr key={b.id}>
                          <td>{b.bill_no}</td>
                          <td>{b.bill_date}</td>
                          <td>{b.company_name || "-"}</td>
                          {products.map((p) => (
                            <td key={p.id}>{b.quantities[String(p.id)] ? qty(b.quantities[String(p.id)]) : ""}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
                <div style={{ display: "flex", gap: 16, fontSize: 12.5, marginTop: 4 }}>
                  <b>Total ({m.name_en}):</b>
                  {products.map((p) => (
                    <span key={p.id}>
                      {p.label}: {qty(m.closing[String(p.id)] ?? 0)} {p.unit}
                    </span>
                  ))}
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

function OpeningBalanceRow({
  product,
  value,
  isExplicit,
  onSave,
}: {
  product: { id: number; label: string; unit: string };
  value: number;
  isExplicit: boolean;
  onSave: (v: number) => void;
}) {
  const [draft, setDraft] = useState(value);
  return (
    <tr>
      <td>{product.label}</td>
      <td>
        <input type="number" value={draft} onChange={(e) => setDraft(Number(e.target.value))} style={{ width: 100 }} />{" "}
        {product.unit}
        {!isExplicit && <span style={{ color: "var(--pk-muted)", fontSize: 11, marginLeft: 6 }}>(carried from last year)</span>}
      </td>
      <td>
        <button className="pk-btn secondary" type="button" onClick={() => onSave(draft)}>
          Save
        </button>
      </td>
    </tr>
  );
}
