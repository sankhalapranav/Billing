import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";

export default function Dashboard() {
  const { t } = useTranslation();

  const farmers = useQuery({ queryKey: ["farmers"], queryFn: () => api.get<any[]>("/api/farmers") });
  const quotations = useQuery({ queryKey: ["quotations"], queryFn: () => api.get<any[]>("/api/quotations") });
  const stock = useQuery({ queryKey: ["stock"], queryFn: () => api.get<any[]>("/api/stock") });

  const pendingQuotations = (quotations.data || []).filter((q) => q.status === "open").length;
  const lowStock = (stock.data || []).filter((s) => s.balance < 10).length;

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
