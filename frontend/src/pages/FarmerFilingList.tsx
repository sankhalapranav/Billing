import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import type { Scheme, SchemeFile } from "../api/types";
import { statusBadgeClass } from "../lib/statusBadge";

// Same shape FarmersDirectory.tsx and Dashboard.tsx already read from
// GET /api/farmers/directory -- the only farmer endpoint that resolves
// village_id to an actual name. Reused here (not re-fetched per-row)
// so this list can show who a filing belongs to and where, which it
// previously didn't show at all.
type FarmerDirectoryRow = { id: number; name: string; mobile: string; village: string | null };

export default function FarmerFilingList() {
  const { t } = useTranslation();
  const [search, setSearch] = useState("");
  // Seeded from the URL so the Scheme Dashboard's own stat cards/stage
  // tiles can deep-link here already filtered (e.g. ?scheme_id=2&status=
  // subsidy_claimed) instead of landing on an unfiltered list the user
  // has to re-filter by hand.
  const [searchParams, setSearchParams] = useSearchParams();
  const schemeId = searchParams.get("scheme_id") || "";
  const status = searchParams.get("status") || "";

  const schemes = useQuery({ queryKey: ["schemes"], queryFn: () => api.get<Scheme[]>("/api/schemes") });
  const farmers = useQuery({
    queryKey: ["farmers-directory"],
    queryFn: () => api.get<FarmerDirectoryRow[]>("/api/farmers/directory"),
  });
  const farmerById = new Map((farmers.data || []).map((f) => [f.id, f]));

  const qs = new URLSearchParams();
  if (search) qs.set("search", search);
  if (schemeId) qs.set("scheme_id", schemeId);
  if (status) qs.set("status", status);
  const files = useQuery({
    queryKey: ["scheme-files", search, schemeId, status],
    queryFn: () => api.get<SchemeFile[]>(`/api/scheme-files${qs.toString() ? `?${qs.toString()}` : ""}`),
  });

  function setFilter(key: "scheme_id" | "status", value: string) {
    const next = new URLSearchParams(searchParams);
    if (value) next.set(key, value);
    else next.delete(key);
    setSearchParams(next);
  }

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.farmerFiling")}</h1>
      </div>
      <div className="pk-page-summary">{t("farmersDirectory.total", { count: files.data?.length || 0 })}</div>

      <div className="pk-card">
        <div style={{ display: "flex", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", flex: 1 }}>
            <input
              className="pk-search"
              style={{ margin: 0 }}
              placeholder={t("common.search") + "..."}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <select value={schemeId} onChange={(e) => setFilter("scheme_id", e.target.value)}>
              <option value="">All schemes</option>
              {(schemes.data || []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name_en}
                </option>
              ))}
            </select>
            <select value={status} onChange={(e) => setFilter("status", e.target.value)}>
              <option value="">All statuses</option>
              {Array.from(new Set((files.data || []).map((f) => f.status))).map((st) => (
                <option key={st} value={st}>
                  {st.replace(/_/g, " ")}
                </option>
              ))}
            </select>
          </div>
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
              <th>Farmer</th>
              <th>Mobile</th>
              <th>Village</th>
              <th>Status</th>
              <th>Area (ha)</th>
              <th>FY</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(files.data || []).map((f) => {
              const farmer = farmerById.get(f.farmer_id);
              return (
                <tr key={f.id}>
                  <td data-label="File No.">{f.file_number}</td>
                  <td data-label="Farmer">{farmer?.name || "-"}</td>
                  <td data-label="Mobile">{farmer?.mobile || "-"}</td>
                  <td data-label="Village">{farmer?.village ?? "-"}</td>
                  <td data-label="Status">
                    <span className={"pk-badge " + statusBadgeClass(f.status)}>{f.status.replace(/_/g, " ")}</span>
                  </td>
                  <td data-label="Area (ha)">{f.irrigation_area_ha ?? "-"}</td>
                  <td data-label="FY">{f.financial_year}</td>
                  <td>
                    <Link to={`/farmer-filing/${f.id}`}>{t("common.open")}</Link>
                  </td>
                </tr>
              );
            })}
            {files.data?.length === 0 && (
              <tr>
                <td colSpan={8} style={{ color: "var(--pk-text-muted)" }}>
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
