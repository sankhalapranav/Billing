import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";

type ReportKey = "sales" | "purchase" | "stock" | "farmers" | "quotations";

// Only these three carry a real per-record date to filter by -- Stock is
// a live snapshot and Farmers has no meaningful "issued on" date, so
// neither gets a date-range picker (see backend/app/routers/reports.py).
const DATE_RANGE_REPORTS = new Set<ReportKey>(["sales", "purchase", "quotations"]);

export default function Reports() {
  const { t } = useTranslation();
  const [ranges, setRanges] = useState<Record<string, { from: string; to: string }>>({});

  const REPORTS: { key: ReportKey; label: string }[] = [
    { key: "sales", label: t("nav.sales") },
    { key: "purchase", label: t("nav.purchase") },
    { key: "stock", label: t("reports.stock") },
    { key: "farmers", label: t("reports.farmers") },
    { key: "quotations", label: t("nav.quotations") },
  ];

  function setRange(key: string, field: "from" | "to", value: string) {
    setRanges((prev) => {
      const base = prev[key] || { from: "", to: "" };
      return { ...prev, [key]: { ...base, [field]: value } };
    });
  }

  function reportUrl(key: ReportKey, format: "csv" | "print") {
    const range = ranges[key] || { from: "", to: "" };
    const params = new URLSearchParams({ format });
    if (DATE_RANGE_REPORTS.has(key)) {
      if (range.from) params.set("date_from", range.from);
      if (range.to) params.set("date_to", range.to);
    }
    return api.printUrl(`/api/reports/${key}?${params.toString()}`);
  }

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.reports")}</h1>
      </div>

      <div className="pk-card">
      {REPORTS.map((r) => {
        const range = ranges[r.key] || { from: "", to: "" };
        return (
          <div
            key={r.key}
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 10,
              padding: "10px 0",
              borderBottom: "1px solid var(--pk-border)",
            }}
          >
            <span style={{ fontWeight: 600, minWidth: 100 }}>{r.label}</span>

            {DATE_RANGE_REPORTS.has(r.key) ? (
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <label style={{ fontSize: 11, color: "var(--pk-text-muted)" }}>{t("reports.dateFrom")}</label>
                <input
                  type="date"
                  value={range.from}
                  onChange={(e) => setRange(r.key, "from", e.target.value)}
                  style={{ padding: "4px 6px", fontSize: 12.5 }}
                />
                <label style={{ fontSize: 11, color: "var(--pk-text-muted)" }}>{t("reports.dateTo")}</label>
                <input
                  type="date"
                  value={range.to}
                  onChange={(e) => setRange(r.key, "to", e.target.value)}
                  style={{ padding: "4px 6px", fontSize: 12.5 }}
                />
              </div>
            ) : (
              <span style={{ fontSize: 11, color: "var(--pk-text-muted)" }}>{t("reports.noDateFilter")}</span>
            )}

            <div style={{ display: "flex", gap: 8 }}>
              <button className="pk-btn secondary" onClick={() => window.open(reportUrl(r.key, "csv"), "_blank")}>
                {t("reports.csv")}
              </button>
              <button className="pk-btn secondary" onClick={() => window.open(reportUrl(r.key, "print"), "_blank")}>
                {t("common.printPdf")}
              </button>
            </div>
          </div>
        );
      })}
      </div>
    </div>
  );
}
