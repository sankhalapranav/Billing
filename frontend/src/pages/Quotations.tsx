import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Quotation } from "../api/types";

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export default function Quotations() {
  const { t } = useTranslation();
  const [search, setSearch] = useState("");
  const quotations = useQuery({
    queryKey: ["quotations", search],
    queryFn: () => api.get<Quotation[]>(`/api/quotations${search ? `?search=${encodeURIComponent(search)}` : ""}`),
  });

  const list = quotations.data || [];
  const totalQuoted = list.reduce((s, q) => s + q.grand_total_paise, 0);

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.quotations")}</h1>
      </div>
      <div className="pk-page-summary">
        <b>{list.length}</b> {t("nav.quotations").toLowerCase()}, <b>₹{rupees(totalQuoted)}</b> total quoted
      </div>

      <div className="pk-stat-grid">
        <div className="pk-stat-card">
          <div className="pk-stat-label">Quotations</div>
          <div className="pk-stat-value">{list.length}</div>
        </div>
        <div className="pk-stat-card">
          <div className="pk-stat-label">Total Quoted</div>
          <div className="pk-stat-value">₹{rupees(totalQuoted)}</div>
        </div>
        <div className="pk-stat-card">
          <div className="pk-stat-label">Price Lapsed</div>
          <div className="pk-stat-value">{list.filter((q) => q.status === "expired").length}</div>
        </div>
      </div>

      <div className="pk-card">
        <div style={{ display: "flex", justifyContent: "space-between", gap: 10 }}>
          <input
            className="pk-search"
            style={{ margin: 0 }}
            placeholder={t("common.search") + "..."}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <Link className="pk-btn" to="/quotations/new">
            + {t("nav.quotationDrafting")}
          </Link>
        </div>
      </div>

      <div className="pk-card">
        <table className="pk-table">
          <thead>
            <tr>
              <th>{t("quotation.number")}</th>
              <th>Date</th>
              <th>Amount</th>
              <th>Remaining</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {list.map((q) => (
              <tr key={q.id}>
                <td>{q.quotation_number}</td>
                <td>{q.date}</td>
                <td>₹{rupees(q.grand_total_paise)}</td>
                <td style={{ color: "var(--pk-danger)" }}>₹{rupees(q.farmer_payable_paise)}</td>
                <td>
                  <Link to={`/quotations/${q.id}`}>{t("common.view")}</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
