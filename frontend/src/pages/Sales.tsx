import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { currentFinancialYear, financialYearOptions } from "../utils/fiscalYear";

type Category = { code: string; label: string; bis_note: string | null; unit: string; group: string };

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
}

function qty(n: number) {
  if (!n) return "—";
  return Number.isInteger(n) ? String(n) : n.toFixed(2);
}

export default function Sales() {
  const [financialYear, setFinancialYear] = useState(currentFinancialYear());
  const [companyId, setCompanyId] = useState<number | "">("");
  const [selectedMonth, setSelectedMonth] = useState("April");

  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api.get<any[]>("/api/manufacturing-companies") });

  const register = useQuery({
    queryKey: ["sales-register", companyId, financialYear],
    queryFn: () =>
      api.get<any>(`/api/sales/annexure-d?financial_year=${financialYear}${companyId ? `&company_id=${companyId}` : ""}`),
  });

  const stockBook = useQuery({
    queryKey: ["stock-book", companyId, financialYear],
    queryFn: () => api.get<any>(`/api/stock/book?company_id=${companyId}&financial_year=${financialYear}`),
    enabled: !!companyId,
  });

  const reg = register.data;
  const categories: Category[] = reg?.categories || [];
  const dripCats = categories.filter((c) => c.group === "drip");
  const sprinklerCats = categories.filter((c) => c.group === "sprinkler");
  const month = reg?.months?.find((m: any) => m.name_en === selectedMonth);

  const stockHasAny = stockBook.data && Object.values(stockBook.data.closing_balances || {}).some((v: any) => v);

  return (
    <div>
      <div className="pk-card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
          <div>
            <div style={{ color: "var(--pk-teal)", fontWeight: 700, fontSize: 12.5, letterSpacing: 0.03 }}>
              ANNEXURE D · FY {financialYear}
            </div>
            <div className="pk-card-title" style={{ marginTop: 2 }}>
              Micro-irrigation components sold, farmer by farmer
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
        </div>
      </div>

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

      <div
        style={{
          background: "var(--pk-warning-bg)",
          color: "var(--pk-warning-text)",
          border: "1px solid #f0dcc0",
          borderRadius: 8,
          padding: "10px 14px",
          marginBottom: 14,
          fontSize: 12.5,
        }}
      >
        <b style={{ textTransform: "uppercase", fontSize: 11, marginRight: 8 }}>Sold to date</b>
        A financial year's sales begin at nil — April carries nothing forward.
      </div>

      {month && (
        <div className="pk-card" style={{ overflowX: "auto" }}>
          <table className="pk-table">
            <thead>
              <tr>
                <th rowSpan={2}>Sr. no.</th>
                <th rowSpan={2}>Scheme</th>
                <th rowSpan={2}>Farmer's name</th>
                <th rowSpan={2}>Village</th>
                <th rowSpan={2}>Taluka</th>
                <th rowSpan={2}>Area (ha)</th>
                <th rowSpan={2}>Bill no.</th>
                <th rowSpan={2}>Bill date</th>
                <th rowSpan={2}>Bill amount</th>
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
                    {c.bis_note && <div style={{ fontWeight: 400, fontSize: 10.5, color: "var(--pk-text-muted)" }}>{c.bis_note}</div>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {month.is_nil ? (
                <tr>
                  <td colSpan={9 + categories.length} style={{ textAlign: "center", fontStyle: "italic", color: "var(--pk-text-muted)" }}>
                    {selectedMonth} — nil. Nothing was sold this month.
                  </td>
                </tr>
              ) : (
                month.rows.map((r: any, i: number) => (
                  <tr key={i}>
                    <td>{i + 1}</td>
                    <td>{r.scheme_name_en}</td>
                    <td>{r.farmer_name}</td>
                    <td>{r.village_en || "-"}</td>
                    <td>{r.taluka_en || "-"}</td>
                    <td>{r.area_ha ?? "-"}</td>
                    <td>{r.invoice_number}</td>
                    <td>{r.bill_date}</td>
                    <td>₹{rupees(r.bill_amount_paise)}</td>
                    {categories.map((c) => (
                      <td key={c.code}>{qty(r.quantities[c.code] ?? 0)}</td>
                    ))}
                  </tr>
                ))
              )}
              <tr style={{ background: "#e8f7f2", fontWeight: 700 }}>
                <td colSpan={9}>Total sales (brought forward + sold this month)</td>
                {categories.map((c) => (
                  <td key={c.code}>{qty(month.total_sales_qty[c.code] ?? 0)}</td>
                ))}
              </tr>
              <tr style={{ background: "#e8f7f2", fontWeight: 700 }}>
                <td colSpan={9}>Grand total — the whole year</td>
                {categories.map((c) => (
                  <td key={c.code}>{qty(reg.grand_total_qty[c.code] ?? 0)}</td>
                ))}
              </tr>
            </tbody>
          </table>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 12, flexWrap: "wrap", gap: 10 }}>
            <p style={{ fontSize: 12.5, color: "var(--pk-text-muted)", margin: 0 }}>
              Filled from the scheme folders — a folder writes its own line here when it is saved, and is corrected on
              the folder.
            </p>
            <div style={{ display: "flex", gap: 8 }}>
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
        </div>
      )}

      <div className="pk-card">
        <div className="pk-card-title">Stock position — {financialYear}</div>
        {!companyId ? (
          <p style={{ color: "var(--pk-text-muted)" }}>Pick an Authorised Company above to see its stock position.</p>
        ) : !stockHasAny ? (
          <p style={{ color: "var(--pk-text-muted)" }}>Nothing has been received yet for this year, so there is no balance to show.</p>
        ) : (
          <table className="pk-table">
            <thead>
              <tr>
                {(stockBook.data.categories || []).map((c: any) => (
                  <th key={c.code}>{c.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                {(stockBook.data.categories || []).map((c: any) => (
                  <td key={c.code}>{qty(stockBook.data.closing_balances[c.code] ?? 0)}</td>
                ))}
              </tr>
            </tbody>
          </table>
        )}
      </div>

      {reg && (
        <div className="pk-card">
          <div style={{ borderLeft: "3px solid var(--pk-teal)", paddingLeft: 12 }}>
            <div style={{ fontWeight: 700, fontSize: 12, color: "var(--pk-teal)", textTransform: "uppercase", marginBottom: 6 }}>
              How it adds up
            </div>
            <p style={{ fontSize: 12.5, margin: "0 0 8px" }}>
              Total sales is everything sold this year, not this month — the brought-forward line sits inside the
              form's own sum, exactly as the opening balance does on the receipt form.
            </p>
            <p style={{ fontSize: 12.5, margin: "0 0 8px" }}>
              Each month is brought forward from the one before. April carries nothing, because a year's sales start
              at nil.
            </p>
            <p style={{ fontSize: 12.5, margin: "0 0 8px" }}>
              Balance material is the year's opening stock — carried from last year, or typed on Purchase — plus
              everything received, less everything sold. It is the figure a stock inspection counts, and the only
              place these two registers meet.
            </p>
            <p style={{ fontSize: 12.5, margin: 0 }}>
              A sheet has no last row: past the rows the form rules, the sheet grows a row for each sale and TOTAL
              SALES still counts every one.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
