import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { CompanyPicker } from "../components/CompanyPicker";
import { currentFinancialYear, financialYearOptions } from "../utils/fiscalYear";

function qty(n: number) {
  if (!n) return "—";
  return Number.isInteger(n) ? String(n) : n.toFixed(2);
}

export default function StockRegister() {
  const { t } = useTranslation();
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

  const overview = useQuery({
    queryKey: ["stock-companies-overview", financialYear],
    queryFn: () => api.get<{ company_id: number; company_name: string; item_count: number; negative_count: number }[]>(
      `/api/stock/companies-overview?financial_year=${financialYear}`
    ),
  });

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.stockRegister")}</h1>
      </div>

      {/* माझा स्टॉक -- one row per authorised company with stock
          activity this year, highlighted when any of its BIS categories
          has gone negative. Picking a row scrolls straight to that
          company's full Stock Book below (the existing picker + table),
          matching the reference app's own company-first stock screen
          instead of starting from a bare dropdown. */}
      {overview.data && overview.data.length > 0 && (
        <div className="pk-card">
          <div className="pk-card-title">{t("stock.myStock")}</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: 10 }}>
            {overview.data.map((row) => (
              <button
                key={row.company_id}
                type="button"
                className={"pk-stock-company-row" + (row.negative_count > 0 ? " negative" : "")}
                onClick={() => setCompanyId(row.company_id)}
              >
                <span className="pk-stock-company-avatar">{row.company_name.charAt(0).toUpperCase()}</span>
                <span className="pk-stock-company-name">{row.company_name}</span>
                <span className="pk-stock-company-meta">
                  {t("stock.itemsCount", { count: row.item_count })}
                  {row.negative_count > 0 && (
                    <span className="pk-stock-company-negative">
                      {" · "}
                      {t("stock.negativeCount", { count: row.negative_count })}
                    </span>
                  )}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
      {low.data && low.data.length > 0 && (
        <div className="pk-card" style={{ borderColor: "var(--pk-danger-border)" }}>
          <div className="pk-card-title" style={{ color: "var(--pk-danger)" }}>
            {t("stock.lowStock")}
          </div>
          {low.data.map((r) => (
            <div
              key={`${r.product_id}-${r.manufacturing_company_id ?? "none"}`}
              className="pk-checklist-item"
              style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)" }}
            >
              {r.category} — {r.size_spec}
              {r.manufacturing_company_name ? ` (${r.manufacturing_company_name})` : ""}: {r.balance} {r.unit}
            </div>
          ))}
        </div>
      )}
      <div className="pk-card">
        <div className="pk-card-title">{t("stock.currentStock")}</div>
        <table className="pk-table">
          <thead>
            <tr>
              <th>{t("common.companyName")}</th>
              <th>{t("stock.category")}</th>
              <th>{t("stock.size")}</th>
              <th>{t("stock.balance")}</th>
              <th>{t("stock.unit")}</th>
            </tr>
          </thead>
          <tbody>
            {(stock.data || []).map((r) => (
              <tr key={`${r.product_id}-${r.manufacturing_company_id ?? "none"}`}>
                <td>{r.manufacturing_company_name || t("stock.unassignedCompany")}</td>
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
          <span>{t("stock.bookTitle")}</span>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              className="pk-btn secondary"
              type="button"
              disabled={!companyId}
              onClick={() =>
                window.open(api.printUrl(`/api/stock/book/print?company_id=${companyId}&financial_year=${financialYear}`), "_blank")
              }
            >
              {t("common.printPdf")}
            </button>
            <button
              className="pk-btn secondary"
              type="button"
              disabled={!companyId}
              onClick={() =>
                window.open(api.printUrl(`/api/stock/book/csv?company_id=${companyId}&financial_year=${financialYear}`), "_blank")
              }
            >
              {t("common.export")}
            </button>
            <button className="pk-btn secondary" type="button" disabled title={t("common.notAvailable")}>
              {t("common.email")}
            </button>
          </div>
        </div>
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
        </div>

        {!companyId ? (
          <p style={{ color: "var(--pk-text-muted)", marginTop: 14 }}>{t("stock.pickCompanyPrompt")}</p>
        ) : (
          <div style={{ overflowX: "auto", marginTop: 14 }}>
            <table className="pk-table">
              <thead>
                <tr>
                  <th colSpan={5 + categories.length} style={{ textAlign: "center", background: "var(--pk-teal-light)" }}>
                    आवक माल — goods in
                  </th>
                  <th colSpan={8 + categories.length} style={{ textAlign: "center", background: "var(--pk-rose-light)" }}>
                    जावक माल — goods out
                  </th>
                  <th colSpan={categories.length} style={{ textAlign: "center", background: "var(--pk-info-light)" }}>
                    शिल्लक माल — stock left
                  </th>
                </tr>
                <tr>
                  <th>{t("common.srNo")}</th>
                  <th>{t("common.companyName")}</th>
                  <th>{t("common.gstNo")}</th>
                  <th>{t("common.billNo")}</th>
                  <th>{t("common.billDate")}</th>
                  {categories.map((c) => (
                    <th key={`in-${c.code}`}>{c.label}</th>
                  ))}
                  <th>{t("sales.srNo")}</th>
                  <th>{t("sales.farmerName")}</th>
                  <th>{t("sales.village")}</th>
                  <th>{t("sales.taluka")}</th>
                  <th>{t("sales.area")}</th>
                  <th>{t("common.billNo")}</th>
                  <th>{t("common.billDate")}</th>
                  <th>{t("sales.billAmount")}</th>
                  {categories.map((c) => (
                    <th key={`out-${c.code}`}>{c.label}</th>
                  ))}
                  {categories.map((c) => (
                    <th key={`bal-${c.code}`}>{c.label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                <tr style={{ background: "var(--pk-warning-bg)" }}>
                  <td colSpan={5}>{t("stock.openingStock", { fy: financialYear })}</td>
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
                      {t("stock.nothingCameInOrOut")}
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
                <tr style={{ background: "var(--pk-info-light)", fontWeight: 700 }}>
                  <td colSpan={5 + categories.length + 8}>{t("stock.balanceFy", { fy: financialYear })}</td>
                  {categories.map((c) => (
                    <td key={`close-${c.code}`}>{qty(book.data.closing_balances[c.code] ?? 0)}</td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        )}

        <p style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginTop: 14 }}>{t("stock.footerNote")}</p>
      </div>
    </div>
  );
}
