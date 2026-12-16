import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Quotation, Scheme, SchemeFile } from "../api/types";

function formatRupees(paise: number): string {
  return "₹" + Math.round(paise / 100).toLocaleString("en-IN");
}

// Matches FarmersDirectory.tsx's own FarmerDirectoryRow -- both read
// GET /api/farmers/directory, the only farmer list endpoint that
// resolves village_id to an actual name (plain GET /api/farmers, used
// below for other pages' dropdowns, returns the bare id and has no
// business showing it in a table at all).
type FarmerDirectoryRow = { id: number; name: string; mobile: string; village: string | null };

export default function Dashboard() {
  const { t, i18n } = useTranslation();

  const farmers = useQuery({
    queryKey: ["farmers-directory"],
    queryFn: () => api.get<FarmerDirectoryRow[]>("/api/farmers/directory"),
  });
  const quotations = useQuery({ queryKey: ["quotations"], queryFn: () => api.get<Quotation[]>("/api/quotations") });
  const schemes = useQuery({ queryKey: ["schemes"], queryFn: () => api.get<Scheme[]>("/api/schemes") });
  const stock = useQuery({ queryKey: ["stock"], queryFn: () => api.get<any[]>("/api/stock") });
  const presanctioned = useQuery({
    queryKey: ["scheme-files", "presanction_received"],
    queryFn: () => api.get<SchemeFile[]>("/api/scheme-files?status=presanction_received"),
  });

  const pendingQuotations = (quotations.data || []).filter((q) => q.status === "open").length;
  const lowStock = (stock.data || []).filter((s) => s.balance < 10).length;
  const openTotalPaise = (quotations.data || [])
    .filter((q) => q.status === "open")
    .reduce((sum, q) => sum + q.grand_total_paise, 0);

  // Surfaced proactively rather than only on the file itself -- a lapsed
  // pre-sanction means the Tax Invoice can no longer follow it, so this is
  // worth catching before the 30-day window closes, not after.
  const expiringPresanctions = (presanctioned.data || [])
    .filter((f) => f.presanction_days_remaining !== null && f.presanction_days_remaining <= 7)
    .sort((a, b) => (a.presanction_days_remaining ?? 0) - (b.presanction_days_remaining ?? 0));

  const schemeById = new Map((schemes.data || []).map((s) => [s.id, s]));
  const bySchemeMap = new Map<string, { label: string; count: number; totalPaise: number }>();
  for (const q of quotations.data || []) {
    const scheme = q.scheme_id != null ? schemeById.get(q.scheme_id) : null;
    const label = scheme ? (i18n.language === "mr" ? scheme.name_mr : scheme.name_en) : t("dashboard.noScheme");
    const key = scheme ? String(scheme.id) : "none";
    const entry = bySchemeMap.get(key) || { label, count: 0, totalPaise: 0 };
    entry.count += 1;
    entry.totalPaise += q.grand_total_paise;
    bySchemeMap.set(key, entry);
  }
  const bySchemeRows = [...bySchemeMap.values()].sort((a, b) => b.totalPaise - a.totalPaise);

  const farmerById = new Map((farmers.data || []).map((f) => [f.id, f]));
  const recentQuotations = [...(quotations.data || [])]
    .sort((a, b) => (a.date < b.date ? 1 : -1))
    .slice(0, 5);

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("dashboard.title")}</h1>
      </div>
      <div className="pk-page-summary">
        {pendingQuotations > 0 ? (
          <>
            <b>{pendingQuotations}</b> {t("dashboard.summaryPending")} <b>{formatRupees(openTotalPaise)}</b>{" "}
            {t("dashboard.summaryPendingSuffix")}
          </>
        ) : (
          t("dashboard.summaryAllClear")
        )}
      </div>

      <div className="pk-stat-grid">
        <StatCard label={t("dashboard.totalFarmers")} value={farmers.data?.length ?? "-"} accent="blue" />
        <StatCard
          label={t("dashboard.quotations")}
          value={quotations.data?.length ?? "-"}
          accent="teal"
          hint={t("dashboard.quotationsHint")}
        />
        <StatCard
          label={t("dashboard.pendingQuotations")}
          value={pendingQuotations}
          accent="amber"
          hint={t("dashboard.pendingQuotationsHint")}
        />
        <StatCard label={t("dashboard.currentStock")} value={stock.data?.length ?? "-"} accent="violet" />
        <StatCard
          label={t("dashboard.lowStock")}
          value={lowStock}
          accent="rose"
          hint={t("dashboard.lowStockHint")}
        />
      </div>

      <div className="pk-card">
        <div className="pk-card-title">{t("dashboard.quickActions")}</div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <Link className="pk-btn" to="/farmer-filing/new">
            {t("dashboard.newFarmer")}
          </Link>
          <Link className="pk-btn secondary" to="/quotations/new">
            {t("dashboard.newQuotation")}
          </Link>
          <Link className="pk-btn secondary" to="/purchase">
            {t("nav.purchase")}
          </Link>
          <Link className="pk-btn secondary" to="/stock-register">
            {t("nav.stockRegister")}
          </Link>
        </div>
      </div>

      {expiringPresanctions.length > 0 && (
        <div className="pk-card">
          <div className="pk-card-title">{t("dashboard.presanctionExpiring")}</div>
          {expiringPresanctions.map((f) => {
            const farmer = farmerById.get(f.farmer_id);
            const expired = (f.presanction_days_remaining ?? 0) < 0;
            return (
              <div
                key={f.id}
                className="pk-checklist-item"
                style={expired ? { background: "var(--pk-rose-light)", color: "var(--pk-rose)" } : undefined}
              >
                <Link to={`/farmer-filing/${f.id}`} style={{ color: "inherit", fontWeight: 700 }}>
                  {f.file_number}
                </Link>{" "}
                — {farmer?.name || "Farmer"} —{" "}
                {expired
                  ? `${t("dashboard.expired")} ${Math.abs(f.presanction_days_remaining ?? 0)} ${t("dashboard.daysAgo")}`
                  : `${f.presanction_days_remaining} ${t("dashboard.daysLeft")}`}
              </div>
            );
          })}
        </div>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 16 }}>
        <div className="pk-card">
          <div className="pk-card-title-row">
            <div className="pk-card-title">{t("dashboard.byScheme")}</div>
            <div className="hint">{t("dashboard.bySchemeHint")}</div>
          </div>
          {bySchemeRows.length === 0 ? (
            <div className="pk-breakdown-empty">{t("dashboard.noQuotationsYet")}</div>
          ) : (
            bySchemeRows.map((row) => (
              <div key={row.label} className="pk-breakdown-row">
                <span>
                  {row.label} · {row.count} {t("dashboard.quotationCount")}
                </span>
                <span className="amount">{formatRupees(row.totalPaise)}</span>
              </div>
            ))
          )}
        </div>

        <div className="pk-card">
          <div className="pk-card-title-row">
            <div className="pk-card-title">{t("dashboard.lately")}</div>
            <Link to="/quotations" className="pk-btn-small" style={{ textDecoration: "none" }}>
              {t("dashboard.quotationBook")}
            </Link>
          </div>
          {recentQuotations.length === 0 ? (
            <div className="pk-breakdown-empty">{t("dashboard.noQuotationsYet")}</div>
          ) : (
            recentQuotations.map((q) => {
              const farmer = farmerById.get(q.farmer_id);
              return (
                <div key={q.id} className="pk-activity-row">
                  <div>
                    <div>{q.date}</div>
                    <div className="meta">{farmer?.name || "-"}</div>
                  </div>
                  <div style={{ textAlign: "right" }}>
                    <div className="amount">{formatRupees(q.grand_total_paise)}</div>
                    <div className="status">{q.status}</div>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>

      <div className="pk-card">
        <div className="pk-card-title">{t("nav.farmerFiling")}</div>
        <table className="pk-table">
          <thead>
            <tr>
              <th>{t("farmer.name")}</th>
              <th>{t("farmer.mobile")}</th>
              <th>{t("farmer.village")}</th>
            </tr>
          </thead>
          <tbody>
            {(farmers.data || []).slice(0, 5).map((f) => (
              <tr key={f.id}>
                <td>{f.name}</td>
                <td>{f.mobile}</td>
                <td>{f.village ?? "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function StatCard({
  label,
  value,
  accent,
  hint,
}: {
  label: string;
  value: React.ReactNode;
  accent?: "blue" | "teal" | "amber" | "violet" | "rose";
  hint?: string;
}) {
  return (
    <div className={"pk-stat-card" + (accent ? ` pk-stat-card--${accent}` : "")}>
      <div className="pk-stat-label">{label}</div>
      <div className="pk-stat-value">{value}</div>
      {hint && <div className="pk-stat-hint">{hint}</div>}
    </div>
  );
}
