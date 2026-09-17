import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { currentFinancialYear, financialYearOptions } from "../utils/fiscalYear";

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
}

function qty(n: number) {
  return Number.isInteger(n) ? String(n) : n.toFixed(2);
}

export default function Sales() {
  const [financialYear, setFinancialYear] = useState(currentFinancialYear());
  const data = useQuery({
    queryKey: ["annexure-d", financialYear],
    queryFn: () => api.get<any>(`/api/sales/annexure-d?financial_year=${financialYear}`),
  });

  const reg = data.data;
  const products: { id: number; label: string; unit: string }[] = reg?.products || [];

  return (
    <div className="pk-card">
      <div className="pk-card-title">Annexure D — Micro-irrigation components sold, farmer by farmer</div>
      <div className="pk-field-grid">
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
        A financial year's sales begin at nil — April carries nothing forward. Filled from the scheme folders; a
        folder writes its own line here when it is saved, and is corrected on the folder.
      </p>

      {reg?.months.map((m: any) => (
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
                  <th>Scheme</th>
                  <th>Farmer</th>
                  <th>Village</th>
                  <th>Taluka</th>
                  <th>Area</th>
                  <th>Bill No.</th>
                  <th>Date</th>
                  <th>Amount</th>
                  {products.map((p) => (
                    <th key={p.id}>{p.label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {m.rows.map((r: any, i: number) => (
                  <tr key={i}>
                    <td>{r.scheme_name_en}</td>
                    <td>{r.farmer_name}</td>
                    <td>{r.village_en || "-"}</td>
                    <td>{r.taluka_en || "-"}</td>
                    <td>{r.area_ha != null ? `${r.area_ha} ha` : "-"}</td>
                    <td>{r.invoice_number}</td>
                    <td>{r.bill_date}</td>
                    <td>₹{rupees(r.bill_amount_paise)}</td>
                    {products.map((p) => (
                      <td key={p.id}>{r.quantities[String(p.id)] ? qty(r.quantities[String(p.id)]) : ""}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div style={{ fontSize: 12.5, marginTop: 4 }}>
            Brought forward: ₹{rupees(m.brought_forward_amount_paise)} + this month: ₹{rupees(m.sales_amount_paise)} ={" "}
            <b>TOTAL SALES: ₹{rupees(m.total_sales_amount_paise)}</b>
          </div>
        </div>
      ))}

      <div style={{ textAlign: "right", fontWeight: 700 }}>
        Grand total — the whole year: ₹{rupees(reg?.grand_total_amount_paise || 0)}
      </div>
    </div>
  );
}
