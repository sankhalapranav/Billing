import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { currentFinancialYear, financialYearOptions } from "../utils/fiscalYear";

function qty(n: number) {
  if (!n) return "—";
  return Number.isInteger(n) ? String(n) : n.toFixed(2);
}

export default function StockRegister() {
  const stock = useQuery({ queryKey: ["stock"], queryFn: () => api.get<any[]>("/api/stock") });
  const low = useQuery({ queryKey: ["stock-low"], queryFn: () => api.get<any[]>("/api/stock/low") });

  const [financialYear, setFinancialYear] = useState(currentFinancialYear());
  const [companyId, setCompanyId] = useState<number | "">("");
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api.get<any[]>("/api/manufacturing-companies") });
  const book = useQuery({
    queryKey: ["stock-book", companyId, financialYear],
    queryFn: () => api.get<any>(`/api/stock/book?company_id=${companyId}&financial_year=${financialYear}`),
    enabled: !!companyId,
  });

  const categories: { code: string; label: string; unit: string }[] = book.data?.categories || [];
  const hasActivity = book.data && (book.data.purchase_bills.length > 0 || book.data.sales_bills.length > 0);

  return (
    <div>
      {low.data && low.data.length > 0 && (
        <div className="pk-card" style={{ borderColor: "#f3caca" }}>
          <div className="pk-card-title" style={{ color: "var(--pk-danger)" }}>
            Low stock
          </div>
          {low.data.map((r) => (
            <div key={r.product_id} className="pk-checklist-item" style={{ background: "#fdeaea", color: "#a83a3a" }}>
              {r.category} — {r.size_spec}: {r.balance} {r.unit}
            </div>
          ))}
        </div>
      )}
      <div className="pk-card">
        <div className="pk-card-title">Current stock</div>
        <table className="pk-table">
          <thead>
            <tr>
              <th>Category</th>
              <th>Size</th>
              <th>Balance</th>
              <th>Unit</th>
            </tr>
          </thead>
          <tbody>
            {(stock.data || []).map((r) => (
              <tr key={r.product_id}>
                <td>{r.category}</td>
                <td>{r.size_spec}</td>
                <td>{r.balance}</td>
                <td>{r.unit}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="pk-card">
        <div style={{ color: "var(--pk-teal)", fontWeight: 700, fontSize: 12.5, letterSpacing: 0.03 }}>
          मालाचे आवक जावक विवरण · STOCK BOOK · FY {financialYear}
        </div>
        <div className="pk-card-title" style={{ marginTop: 2, display: "flex", justifyContent: "space-between" }}>
          <span>Stock Book</span>
          <div style={{ display: "flex", gap: 8 }}>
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
        </div>

        {!companyId ? (
          <p style={{ color: "var(--pk-text-muted)", marginTop: 14 }}>Pick an Authorised Company above to see its Stock Book.</p>
        ) : (
          <div style={{ overflowX: "auto", marginTop: 14 }}>
            <table className="pk-table">
              <thead>
                <tr>
                  <th colSpan={5 + categories.length} style={{ textAlign: "center", background: "#e8f7f2" }}>
                    आवक माल — goods in
                  </th>
                  <th colSpan={8 + categories.length} style={{ textAlign: "center", background: "#fdeeee" }}>
                    जावक माल — goods out
                  </th>
                  <th colSpan={categories.length} style={{ textAlign: "center", background: "#e6eefb" }}>
                    शिल्लक माल — stock left
                  </th>
                </tr>
                <tr>
                  <th>Sr. no.</th>
                  <th>Company name</th>
                  <th>GST no.</th>
                  <th>Bill no.</th>
                  <th>Bill date</th>
                  {categories.map((c) => (
                    <th key={`in-${c.code}`}>{c.label}</th>
                  ))}
                  <th>Sr. no.</th>
                  <th>Farmer's name</th>
                  <th>Village</th>
                  <th>Taluka</th>
                  <th>Area (ha)</th>
                  <th>Bill no.</th>
                  <th>Bill date</th>
                  <th>Bill amount</th>
                  {categories.map((c) => (
                    <th key={`out-${c.code}`}>{c.label}</th>
                  ))}
                  {categories.map((c) => (
                    <th key={`bal-${c.code}`}>{c.label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                <tr style={{ background: "#fdf1e4" }}>
                  <td colSpan={5}>Opening stock {financialYear}</td>
                  {categories.map((c) => (
                    <td key={`open-in-${c.code}`}></td>
                  ))}
                  <td colSpan={8}></td>
                  {categories.map((c) => (
                    <td key={`open-out-${c.code}`}></td>
                  ))}
                  {categories.map((c) => (
                    <td key={`open-bal-${c.code}`}>{qty(book.data.opening_balances[c.code] ?? 0)}</td>
                  ))}
                </tr>
                {!hasActivity ? (
                  <tr>
                    <td colSpan={13 + categories.length * 3} style={{ textAlign: "center", fontStyle: "italic", color: "var(--pk-text-muted)" }}>
                      Nothing has come in or gone out under this company this year.
                    </td>
                  </tr>
                ) : (
                  Array.from({ length: Math.max(book.data.purchase_bills.length, book.data.sales_bills.length) }).map((_, i) => {
                    const inRow = book.data.purchase_bills[i];
                    const outRow = book.data.sales_bills[i];
                    return (
                      <tr key={i}>
                        <td>{inRow ? i + 1 : ""}</td>
                        <td>{inRow?.company_name || ""}</td>
                        <td>{inRow?.gstin || ""}</td>
                        <td>{inRow?.bill_no || ""}</td>
                        <td>{inRow?.bill_date || ""}</td>
                        {categories.map((c) => (
                          <td key={`in-${c.code}-${i}`}>{inRow ? qty(inRow.quantities[c.code] ?? 0) : ""}</td>
                        ))}
                        <td>{outRow ? i + 1 : ""}</td>
                        <td>{outRow?.farmer_name || ""}</td>
                        <td>{outRow?.village_en || ""}</td>
                        <td>{outRow?.taluka_en || ""}</td>
                        <td>{outRow?.area_ha ?? ""}</td>
                        <td>{outRow?.invoice_number || ""}</td>
                        <td>{outRow?.bill_date || ""}</td>
                        <td>{outRow ? `₹${(outRow.bill_amount_paise / 100).toFixed(2)}` : ""}</td>
                        {categories.map((c) => (
                          <td key={`out-${c.code}-${i}`}>{outRow ? qty(outRow.quantities[c.code] ?? 0) : ""}</td>
                        ))}
                        {categories.map((c) => (
                          <td key={`bal-${c.code}-${i}`}></td>
                        ))}
                      </tr>
                    );
                  })
                )}
                <tr style={{ background: "#e6eefb", fontWeight: 700 }}>
                  <td colSpan={5 + categories.length + 8}>Balance — {financialYear}</td>
                  {categories.map((c) => (
                    <td key={`close-${c.code}`}>{qty(book.data.closing_balances[c.code] ?? 0)}</td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        )}

        <p style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginTop: 14 }}>
          Nothing is typed on this sheet. The goods in are the receipts entered in Purchase, the goods out are the
          folders billed on Sales, and the stock left is one running from the other — so the book cannot disagree
          with the returns it is checked against.
        </p>
      </div>
    </div>
  );
}
