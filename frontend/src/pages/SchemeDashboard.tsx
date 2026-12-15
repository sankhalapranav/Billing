import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Scheme } from "../api/types";

export default function SchemeDashboard() {
  const schemes = useQuery({ queryKey: ["schemes"], queryFn: () => api.get<Scheme[]>("/api/schemes") });
  const pocra = (schemes.data || []).find((s) => s.code === "POCRA");
  const dashboard = useQuery({
    queryKey: ["scheme-dashboard", pocra?.id],
    queryFn: () => api.get<any>(`/api/schemes/${pocra!.id}/dashboard`),
    enabled: !!pocra,
  });

  return (
    <div>
      <div className="pk-page-header">
        <h1>Scheme Dashboard</h1>
      </div>

      {dashboard.data && (
        <div className="pk-card">
          <div className="pk-stat-grid">
            <div className="pk-stat-card">
              <div className="pk-stat-label">Files</div>
              <div className="pk-stat-value">{dashboard.data.files_count}</div>
            </div>
            <div className="pk-stat-card">
              <div className="pk-stat-label">Area Covered</div>
              <div className="pk-stat-value">{dashboard.data.area_covered_ha} ha</div>
            </div>
          </div>
          <div className="pk-card-title" style={{ marginTop: 10 }}>
            Files pipeline
          </div>
          <div className="pk-stat-grid">
            {Object.entries(dashboard.data.stage_counts).map(([stage, count]) => (
              <div className="pk-stat-card" key={stage}>
                <div className="pk-stat-label">{stage.replace(/_/g, " ")}</div>
                <div className="pk-stat-value">{count as number}</div>
              </div>
            ))}
          </div>
          <div className="pk-card-title" style={{ marginTop: 10 }}>
            By village
          </div>
          <table className="pk-table">
            <tbody>
              {dashboard.data.by_village.map((v: any) => (
                <tr key={v.village}>
                  <td>{v.village}</td>
                  <td>{v.count} file(s)</td>
                  <td>{v.area_ha.toFixed(2)} ha</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="pk-card">
        <div className="pk-card-title">Which scheme this folder is being filed under</div>
        {(schemes.data || []).map((s) => (
          <div key={s.id} style={{ padding: "10px 0", borderBottom: "1px solid var(--pk-border)" }}>
            <div style={{ fontWeight: 600 }}>
              {s.name_en} <span className="pk-badge">{s.code}</span>
              {!s.is_built && <span style={{ marginLeft: 8, fontSize: 11, color: "var(--pk-text-muted)" }}>not set up yet</span>}
            </div>
            <div style={{ fontSize: 12, color: "var(--pk-text-muted)" }}>{s.description_en}</div>
            <div style={{ fontSize: 11.5, marginTop: 2 }}>{s.authority_note}</div>
            {s.is_built && (
              <Link to={`/farmer-filing?scheme=${s.id}`} style={{ fontSize: 12.5 }}>
                Open files →
              </Link>
            )}
          </div>
        ))}
        <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: 8 }}>
          Only PoCRA's micro-irrigation component is built. The other schemes are listed for reference — nothing can
          be filed under them here yet.
        </div>
      </div>
    </div>
  );
}
