import { Fragment, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { currentFinancialYear, financialYearOptions } from "../utils/fiscalYear";

function qty(n: number) {
  return Number.isInteger(n) ? String(n) : n.toFixed(2);
}

export default function StockRegister() {
  const stock = useQuery({ queryKey: ["stock"], queryFn: () => api.get<any[]>("/api/stock") });
  const low = useQuery({ queryKey: ["stock-low"], queryFn: () => api.get<any[]>("/api/stock/low") });

  const [financialYear, setFinancialYear] = useState(currentFinancialYear());
  const [companyId, setCompanyId] = useState<number | "">("");
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api.get<any[]>("/api/manufacturing-companies") });
  const book = useQuery({
    queryKey: ["stock-book", financialYear, companyId],
    queryFn: () => api.get<any>(`/api/stock/book?financial_year=${financialYear}${companyId ? `&company_id=${companyId}` : ""}`),
  });

  const products: { id: number; label: string; unit: string }[] = book.data?.products || [];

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
        <div className="pk-card-title">मालाचे आवक जावक विवरण — Stock Book</div>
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
        <p style={{ fontSize: 12.5, color: "var(--pk-muted)" }}>
          Nothing is typed on this sheet. The goods in are the receipts entered in Purchase, the goods out are the
          bills billed on Sales, and the stock left is one running from the other — so the book cannot disagree with
          the returns it is checked against.
        </p>

        {products.length === 0 ? (
          <p style={{ color: "var(--pk-muted)" }}>Nothing has come in or gone out under this company this year.</p>
        ) : (
          <table className="pk-table">
            <thead>
              <tr>
                <th>Month</th>
                {products.map((p) => (
                  <th key={p.id} colSpan={3}>
                    {p.label}
                  </th>
                ))}
              </tr>
              <tr>
                <th></th>
                {products.map((p) => (
                  <Fragment key={p.id}>
                    <th>In</th>
                    <th>Out</th>
                    <th>Balance</th>
                  </Fragment>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>
                  <b>Opening {financialYear}</b>
                </td>
                {products.map((p) => (
                  <td key={p.id} colSpan={3} style={{ textAlign: "center" }}>
                    {qty(book.data.opening_balances[String(p.id)] ?? 0)} {p.unit}
                  </td>
                ))}
              </tr>
              {book.data.months.map((m: any) => (
                <tr key={m.month}>
                  <td>
                    {m.name_en} {m.calendar_year}
                  </td>
                  {products.map((p) => (
                    <Fragment key={p.id}>
                      <td>{qty(m.goods_in[String(p.id)] ?? 0)}</td>
                      <td>{qty(m.goods_out[String(p.id)] ?? 0)}</td>
                      <td>
                        <b>{qty(m.balance[String(p.id)] ?? 0)}</b>
                      </td>
                    </Fragment>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
