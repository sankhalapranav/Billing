import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Quotation } from "../api/types";

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
}

export default function QuotationDrafting() {
  const quotations = useQuery({ queryKey: ["quotations"], queryFn: () => api.get<Quotation[]>("/api/quotations") });
  const list = quotations.data || [];
  const totalQuoted = list.reduce((s, q) => s + q.grand_total_paise, 0);
  const billed = list.filter((q) => q.status === "billed");

  return (
    <div>
      <div className="pk-page-header">
        <h1>Quotation Drafting</h1>
      </div>
      <div className="pk-page-summary">
        {list.length === 0
          ? "No quotations written yet."
          : `${list.length} quotation${list.length === 1 ? "" : "s"} written, ${billed.length} billed.`}
      </div>
      <div className="pk-stat-grid">
        <div className="pk-stat-card">
          <div className="pk-stat-label">Quotations</div>
          <div className="pk-stat-value">{list.length}</div>
        </div>
        <div className="pk-stat-card">
          <div className="pk-stat-label">Value Quoted</div>
          <div className="pk-stat-value">₹{rupees(totalQuoted)}</div>
          <div className="pk-stat-hint">Asked for. Not money taken — a quotation is a price, not a sale.</div>
        </div>
        <div className="pk-stat-card">
          <div className="pk-stat-label">Became Bills</div>
          <div className="pk-stat-value">
            {billed.length} · {list.length ? Math.round((billed.length / list.length) * 100) : 0}%
          </div>
        </div>
      </div>

      <div className="pk-card">
        <div className="pk-card-title">Lately</div>
        <table className="pk-table">
          <tbody>
            {list.slice(0, 8).map((q) => (
              <tr key={q.id}>
                <td>{q.date}</td>
                <td>{q.quotation_number}</td>
                <td>₹{rupees(q.grand_total_paise)}</td>
                <td>{q.status}</td>
                <td>
                  <Link to={`/quotations/${q.id}`}>Open</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Link className="pk-btn" to="/quotations/new">
        + New quotation
      </Link>
    </div>
  );
}
