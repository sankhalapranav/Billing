import { useState } from "react";
import { useTranslation } from "react-i18next";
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
  const { t } = useTranslation();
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
              {t("sales.annexureLabel", { fy: financialYear })}
            </div>
            <div className="pk-card-title" style={{ marginTop: 2 }}>
              {t("sales.title")}
            </div>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button className="pk-btn secondary" type="button" disabled title={t("common.notAvailable")}>
              {t("common.import")}
            </button>
            <button
              className="pk-btn secondary"
              type="button"
              onClick={() =>
                window.open(
                  api.printUrl(
                    `/api/sales/annexure-d/csv?financial_year=${financialYear}${companyId ? `&company_id=${companyId}` : ""}`
                  ),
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
        <div className="pk-field-grid" style={{ marginTop: 14 }}>
          <div className="pk-field">
            <label>{t("common.authorisedCompany")}</label>
            <select value={companyId} onChange={(e) => setCompanyId(e.target.value ? Number(e.target.value) : "")}>
              <option value="">{t("common.nameCompanyFirst")}</option>
              {(companies.data || []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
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
                {m.is_nil ? t("common.nil") : "—"}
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
        <b style={{ textTransform: "uppercase", fontSize: 11, marginRight: 8 }}>{t("sales.soldToDate")}</b>
        {t("sales.salesStartAtNil")}
      </div>

      {month && (
        <div className="pk-card" style={{ overflowX: "auto" }}>
          <table className="pk-table">
            <thead>
              <tr>
                <th rowSpan={2}>{t("sales.srNo")}</th>
                <th rowSpan={2}>{t("sales.scheme")}</th>
                <th rowSpan={2}>{t("sales.farmerName")}</th>
                <th rowSpan={2}>{t("sales.village")}</th>
                <th rowSpan={2}>{t("sales.taluka")}</th>
                <th rowSpan={2}>{t("sales.area")}</th>
                <th rowSpan={2}>{t("sales.invoiceNo")}</th>
                <th rowSpan={2}>{t("sales.billDate")}</th>
                <th rowSpan={2}>{t("sales.billAmount")}</th>
                <th colSpan={dripCats.length} style={{ textAlign: "center", background: "#e8f7f2" }}>
                  {t("purchase.dripComponent")}
                </th>
                <th colSpan={sprinklerCats.length} style={{ textAlign: "center", background: "#e6eefb" }}>
                  {t("purchase.sprinklerComponent")}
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
                    {t("sales.monthNil", { month: selectedMonth })}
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
                <td colSpan={9}>{t("sales.totalSalesBroughtForward")}</td>
                {categories.map((c) => (
                  <td key={c.code}>{qty(month.total_sales_qty[c.code] ?? 0)}</td>
                ))}
              </tr>
              <tr style={{ background: "#e8f7f2", fontWeight: 700 }}>
                <td colSpan={9}>{t("sales.groundTotal")}</td>
                {categories.map((c) => (
                  <td key={c.code}>{qty(reg.grand_total_qty[c.code] ?? 0)}</td>
                ))}
              </tr>
            </tbody>
          </table>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 12, flexWrap: "wrap", gap: 10 }}>
            <p style={{ fontSize: 12.5, color: "var(--pk-text-muted)", margin: 0 }}>{t("sales.filledFromFoldersHint")}</p>
            <div style={{ display: "flex", gap: 8 }}>
              <button
                className="pk-btn secondary"
                type="button"
                onClick={() =>
                  window.open(
                    api.printUrl(`/api/sales/annexure-d/print?financial_year=${financialYear}${companyId ? `&company_id=${companyId}` : ""}`),
                    "_blank"
                  )
                }
              >
                {t("common.printPdfWholeYear")}
              </button>
            </div>
          </div>
        </div>
      )}

      <div className="pk-card">
        <div className="pk-card-title">{t("sales.stockPositionTitle", { fy: financialYear })}</div>
        {!companyId ? (
          <p style={{ color: "var(--pk-text-muted)" }}>{t("sales.pickCompanyStockPrompt")}</p>
        ) : !stockHasAny ? (
          <p style={{ color: "var(--pk-text-muted)" }}>{t("sales.nothingReceivedYet")}</p>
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
              {t("purchase.howItAddsUp")}
            </div>
            <p style={{ fontSize: 12.5, margin: "0 0 8px" }}>{t("sales.howItAddsUp1")}</p>
            <p style={{ fontSize: 12.5, margin: "0 0 8px" }}>{t("sales.howItAddsUp2")}</p>
            <p style={{ fontSize: 12.5, margin: "0 0 8px" }}>{t("sales.howItAddsUp3")}</p>
            <p style={{ fontSize: 12.5, margin: 0 }}>{t("sales.howItAddsUp4")}</p>
          </div>
        </div>
      )}
    </div>
  );
}
