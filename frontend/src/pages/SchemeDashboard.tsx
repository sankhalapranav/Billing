import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Scheme } from "../api/types";

type DashboardData = {
  files_count: number;
  area_covered_ha: number;
  stage_counts: Record<string, number>;
  by_village: { village: string; count: number; area_ha: number }[];
};

type SubsidyRate = {
  id: number;
  revision_label: string;
  sc_st_pct: number;
  small_farmer_pct: number;
  other_pct: number;
  small_farmer_threshold_ha: number;
  effective_from: string;
  is_active: boolean;
};

// PoCRA and PMKSY are real, separate, selectable filing workflows (each
// with its own documents -- see app/services/papers.py's
// POCRA_PAPERS/PMKSY_PAPERS) and each therefore gets its own dashboard
// here, picked by tab rather than silently assumed to be PoCRA the way
// this page used to work. RKVY stays listed below as reference only --
// Scheme.is_built is false for it, so it's never a tab here and the
// backend already refuses to file under it (scheme_files.py).
export default function SchemeDashboard() {
  const schemes = useQuery({ queryKey: ["schemes"], queryFn: () => api.get<Scheme[]>("/api/schemes") });
  const builtSchemes = (schemes.data || []).filter((s) => s.is_built);
  const referenceSchemes = (schemes.data || []).filter((s) => !s.is_built);

  const [selectedId, setSelectedId] = useState<number | null>(null);
  const activeId = selectedId ?? builtSchemes[0]?.id ?? null;
  const activeScheme = builtSchemes.find((s) => s.id === activeId);

  const [search, setSearch] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const qs = new URLSearchParams();
  if (search) qs.set("search", search);
  if (dateFrom) qs.set("date_from", dateFrom);
  if (dateTo) qs.set("date_to", dateTo);

  const dashboard = useQuery({
    queryKey: ["scheme-dashboard", activeId, search, dateFrom, dateTo],
    queryFn: () => api.get<DashboardData>(`/api/schemes/${activeId}/dashboard${qs.toString() ? `?${qs.toString()}` : ""}`),
    enabled: !!activeId,
  });

  const rates = useQuery({
    queryKey: ["subsidy-rates", activeId],
    queryFn: () => api.get<SubsidyRate[]>(`/api/schemes/${activeId}/subsidy-rates`),
    enabled: !!activeId,
  });
  const activeRate = (rates.data || []).find((r) => r.is_active);

  function filingsLink(extra?: Record<string, string>) {
    const p = new URLSearchParams();
    if (activeId) p.set("scheme_id", String(activeId));
    if (search) p.set("search", search);
    Object.entries(extra || {}).forEach(([k, v]) => p.set(k, v));
    return `/farmer-filing?${p.toString()}`;
  }

  return (
    <div>
      <div className="pk-page-header">
        <h1>Scheme Dashboard</h1>
      </div>

      {/* Scheme-wise tabs -- each built scheme's own dashboard, never a
          mixed/combined view that would blur which documents or subsidy
          rate apply to which filing. */}
      <div style={{ display: "flex", gap: 8, marginBottom: 14 }}>
        {builtSchemes.map((s) => (
          <button
            key={s.id}
            type="button"
            className={s.id === activeId ? "pk-btn" : "pk-btn secondary"}
            onClick={() => setSelectedId(s.id)}
          >
            {s.name_en}
          </button>
        ))}
        {builtSchemes.length === 0 && (
          <div style={{ color: "var(--pk-text-muted)", fontSize: 13 }}>No scheme is set up for filing yet.</div>
        )}
      </div>

      {activeScheme && (
        <div className="pk-card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: 10 }}>
            <div>
              <div className="pk-card-title" style={{ marginBottom: 2 }}>
                {activeScheme.name_en} <span className="pk-badge">{activeScheme.code}</span>
              </div>
              <div style={{ fontSize: 12, color: "var(--pk-text-muted)" }}>{activeScheme.description_en}</div>
            </div>
            {activeRate && (
              <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", textAlign: "right" }}>
                Subsidy rate "{activeRate.revision_label}" effective {activeRate.effective_from}
                <br />
                SC/ST {activeRate.sc_st_pct}% · Small farmer (≤{activeRate.small_farmer_threshold_ha} ha) {activeRate.small_farmer_pct}% ·
                Other {activeRate.other_pct}%
              </div>
            )}
          </div>

          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", margin: "14px 0" }}>
            <input
              className="pk-search"
              style={{ margin: 0 }}
              placeholder="Search farmer, mobile or file no..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <label style={{ fontSize: 12, display: "flex", alignItems: "center", gap: 6 }}>
              From
              <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
            </label>
            <label style={{ fontSize: 12, display: "flex", alignItems: "center", gap: 6 }}>
              To
              <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
            </label>
          </div>

          {dashboard.data && (
            <>
              <div className="pk-stat-grid">
                <Link to={filingsLink()} className="pk-stat-card" style={{ textDecoration: "none", color: "inherit" }}>
                  <div className="pk-stat-label">Total Applications</div>
                  <div className="pk-stat-value">{dashboard.data.files_count}</div>
                </Link>
                <div className="pk-stat-card">
                  <div className="pk-stat-label">Area Covered</div>
                  <div className="pk-stat-value">{dashboard.data.area_covered_ha} ha</div>
                </div>
              </div>

              <div className="pk-card-title" style={{ marginTop: 10 }}>
                Applications by status
              </div>
              <div className="pk-stat-grid">
                {Object.entries(dashboard.data.stage_counts).map(([stage, count]) => (
                  <Link
                    key={stage}
                    to={filingsLink({ status: stage })}
                    className="pk-stat-card"
                    style={{ textDecoration: "none", color: "inherit" }}
                  >
                    <div className="pk-stat-label">{stage.replace(/_/g, " ")}</div>
                    <div className="pk-stat-value">{count as number}</div>
                  </Link>
                ))}
              </div>

              <div className="pk-card-title" style={{ marginTop: 10 }}>
                Village-wise summary
              </div>
              <table className="pk-table">
                <tbody>
                  {dashboard.data.by_village.map((v) => (
                    <tr key={v.village}>
                      <td data-label="Village">{v.village}</td>
                      <td data-label="Files">{v.count} file(s)</td>
                      <td data-label="Area">{v.area_ha.toFixed(2)} ha</td>
                    </tr>
                  ))}
                  {dashboard.data.by_village.length === 0 && (
                    <tr>
                      <td style={{ color: "var(--pk-text-muted)" }}>No filings match this filter yet.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </>
          )}
        </div>
      )}

      <div className="pk-card">
        <div className="pk-card-title">Other schemes (reference only)</div>
        {referenceSchemes.map((s) => (
          <div key={s.id} style={{ padding: "10px 0", borderBottom: "1px solid var(--pk-border)" }}>
            <div style={{ fontWeight: 600 }}>
              {s.name_en} <span className="pk-badge">{s.code}</span>
              <span style={{ marginLeft: 8, fontSize: 11, color: "var(--pk-text-muted)" }}>
                not configured -- not available for filing
              </span>
            </div>
            <div style={{ fontSize: 12, color: "var(--pk-text-muted)" }}>{s.description_en}</div>
            <div style={{ fontSize: 11.5, marginTop: 2 }}>{s.authority_note}</div>
          </div>
        ))}
        {referenceSchemes.length === 0 && (
          <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)" }}>No other schemes listed.</div>
        )}
      </div>
    </div>
  );
}
