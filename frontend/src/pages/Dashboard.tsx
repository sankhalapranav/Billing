import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { SchemeFile } from "../api/types";

export default function Dashboard() {
  const { t } = useTranslation();

  const farmers = useQuery({ queryKey: ["farmers"], queryFn: () => api.get<any[]>("/api/farmers") });
  const quotations = useQuery({ queryKey: ["quotations"], queryFn: () => api.get<any[]>("/api/quotations") });
  const stock = useQuery({ queryKey: ["stock"], queryFn: () => api.get<any[]>("/api/stock") });
  const presanctioned = useQuery({
    queryKey: ["scheme-files", "presanction_received"],
    queryFn: () => api.get<SchemeFile[]>("/api/scheme-files?status=presanction_received"),
  });

  const pendingQuotations = (quotations.data || []).filter((q) => q.status === "open").length;
  const lowStock = (stock.data || []).filter((s) => s.balance < 10).length;
  // Surfaced proactively rather than only on the file itself -- a lapsed
  // pre-sanction means the Tax Invoice can no longer follow it, so this is
  // worth catching before the 30-day window closes, not after.
  const expiringPresanctions = (presanctioned.data || [])
    .filter((f) => f.presanction_days_remaining !== null && f.presanction_days_remaining <= 7)
    .sort((a, b) => (a.presanction_days_remaining ?? 0) - (b.presanction_days_remaining ?? 0));

  return (
    <div>
      <div className="pk-stat-grid">
        <StatCard label={t("dashboard.totalFarmers")} value={farmers.data?.length ?? "-"} accent="blue" />
        <StatCard label={t("dashboard.quotations")} value={quotations.data?.length ?? "-"} accent="teal" />
        <StatCard label={t("dashboard.pendingQuotations")} value={pendingQuotations} accent="amber" />
        <StatCard label={t("dashboard.currentStock")} value={stock.data?.length ?? "-"} accent="violet" />
        <StatCard label={t("dashboard.lowStock")} value={lowStock} accent="rose" />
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
          <div className="pk-card-title">Pre-sanction expiring soon</div>
          {expiringPresanctions.map((f) => {
            const farmer = (farmers.data || []).find((fm) => fm.id === f.farmer_id);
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
                  ? `expired ${Math.abs(f.presanction_days_remaining ?? 0)} day(s) ago`
                  : `${f.presanction_days_remaining} day(s) left`}
              </div>
            );
          })}
        </div>
      )}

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
                <td>{f.village_id ?? "-"}</td>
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
}: {
  label: string;
  value: React.ReactNode;
  accent?: "blue" | "teal" | "amber" | "violet" | "rose";
}) {
  return (
    <div className={"pk-stat-card" + (accent ? ` pk-stat-card--${accent}` : "")}>
      <div className="pk-stat-label">{label}</div>
      <div className="pk-stat-value">{value}</div>
    </div>
  );
}
