import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { SchemeFile } from "../api/types";
import { statusBadgeClass } from "../lib/statusBadge";

export default function FarmerFilingList() {
  const { t } = useTranslation();
  const [search, setSearch] = useState("");
  const files = useQuery({
    queryKey: ["scheme-files", search],
    queryFn: () => api.get<SchemeFile[]>(`/api/scheme-files${search ? `?search=${encodeURIComponent(search)}` : ""}`),
  });

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.farmerFiling")}</h1>
      </div>
      <div className="pk-page-summary">{t("farmersDirectory.total", { count: files.data?.length || 0 })}</div>

      <div className="pk-card">
        <div style={{ display: "flex", justifyContent: "space-between", gap: 10 }}>
          <input
            className="pk-search"
            style={{ margin: 0 }}
            placeholder={t("common.search") + "..."}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <Link className="pk-btn" to="/farmer-filing/new">
            + {t("common.new")}
          </Link>
        </div>
      </div>

      <div className="pk-card">
        <table className="pk-table">
          <thead>
            <tr>
              <th>File No.</th>
              <th>Status</th>
              <th>Area (ha)</th>
              <th>FY</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(files.data || []).map((f) => (
              <tr key={f.id}>
                <td>{f.file_number}</td>
                <td>
                  <span className={"pk-badge " + statusBadgeClass(f.status)}>{f.status.replace(/_/g, " ")}</span>
                </td>
                <td>{f.irrigation_area_ha ?? "-"}</td>
                <td>{f.financial_year}</td>
                <td>
                  <Link to={`/farmer-filing/${f.id}`}>{t("common.open")}</Link>
                </td>
              </tr>
            ))}
            {files.data?.length === 0 && (
              <tr>
                <td colSpan={5} style={{ color: "var(--pk-text-muted)" }}>
                  No files yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
